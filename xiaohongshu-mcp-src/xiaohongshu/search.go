package xiaohongshu

import (
	"context"
	"encoding/base64"
	"encoding/json"
	"fmt"
	"math"
	"net/url"
	"slices"
	"strconv"
	"strings"
	"sync"
	"time"

	"github.com/go-rod/rod"
	"github.com/go-rod/rod/lib/proto"
	"github.com/sirupsen/logrus"
	"github.com/xpzouying/xiaohongshu-mcp/errors"
	"github.com/xpzouying/xiaohongshu-mcp/humanize"
)

type SearchResult struct {
	Search struct {
		Feeds FeedsValue `json:"feeds"`
	} `json:"search"`
}

// FilterOption 筛选选项结构体
type FilterOption struct {
	SortBy      string `json:"sort_by,omitempty" jsonschema:"排序依据: 综合|最新|最多点赞|最多评论|最多收藏,默认为'综合'"`
	NoteType    string `json:"note_type,omitempty" jsonschema:"笔记类型: 不限|视频|图文,默认为'不限'"`
	PublishTime string `json:"publish_time,omitempty" jsonschema:"发布时间: 不限|一天内|一周内|半年内,默认为'不限'"`
	SearchScope string `json:"search_scope,omitempty" jsonschema:"搜索范围: 不限|已看过|未看过|已关注,默认为'不限'"`
	Location    string `json:"location,omitempty" jsonschema:"位置距离: 不限|同城|附近,默认为'不限'"`
}

// filterGroup 面板上的一个筛选组：标签是什么、对应入参的哪个字段、允许哪些取值。
//
// 组和选项一律按文本定位，不用序号。面板里同一个选项可能渲染成多个 div.tags
// （数量随视口而变），首项是否重复各组也不一致，下标对不齐。
type filterGroup struct {
	label   string                    // 面板上这一组的标签文本
	pick    func(FilterOption) string // 从入参里取这一组的值
	allowed []string                  // 合法取值；在打开页面之前就能挡掉写错的值
}

var filterGroups = []filterGroup{
	{"排序依据", func(f FilterOption) string { return f.SortBy },
		[]string{"综合", "最新", "最多点赞", "最多评论", "最多收藏"}},
	{"笔记类型", func(f FilterOption) string { return f.NoteType },
		[]string{"不限", "视频", "图文"}},
	{"发布时间", func(f FilterOption) string { return f.PublishTime },
		[]string{"不限", "一天内", "一周内", "半年内"}},
	{"搜索范围", func(f FilterOption) string { return f.SearchScope },
		[]string{"不限", "已看过", "未看过", "已关注"}},
	{"位置距离", func(f FilterOption) string { return f.Location },
		[]string{"不限", "同城", "附近"}},
}

// pendingFilter 一个待应用的筛选项。
type pendingFilter struct {
	group  string // 组标签
	option string // 选项文本
}

// collectFilters 把入参展开成待应用的筛选项，顺便校验取值。
//
// 校验放在这里是为了在打开浏览器之前就挡掉写错的值——否则要等导航、悬停、
// 在面板里找不到之后才能报错，等于为了说一句"你写错了"先向平台发一次请求。
func collectFilters(filters []FilterOption) ([]pendingFilter, error) {
	var pending []pendingFilter

	for _, f := range filters {
		for _, g := range filterGroups {
			value := g.pick(f)
			if value == "" {
				continue
			}
			if !slices.Contains(g.allowed, value) {
				return nil, fmt.Errorf("%s 不支持 %q，可选：%s",
					g.label, value, strings.Join(g.allowed, "、"))
			}
			pending = append(pending, pendingFilter{group: g.label, option: value})
		}
	}

	return pending, nil
}

type SearchAction struct {
	page *rod.Page
}

func NewSearchAction(page *rod.Page) *SearchAction {
	pp := page.Timeout(60 * time.Second)

	return &SearchAction{page: pp}
}

const (
	defaultSearchMaxItems     = 3000
	defaultStopNoMatchScrolls = 5
	maxStagnantScrolls        = 5
	maxSearchScrollRounds     = 250
	deepSearchPageTimeout     = 5 * time.Minute
	deepSearchSoftBudget      = 4*time.Minute + 20*time.Second
	dynamicScrollWaitTimeout  = 3500 * time.Millisecond
	dynamicScrollRetryTrigger = 2000 * time.Millisecond
	dynamicScrollPollInterval = 300 * time.Millisecond
)

// SearchStopReason 表示深度搜索结束的具体原因。
type SearchStopReason string

const (
	StopReasonNoMore            SearchStopReason = "no_more"
	StopReasonLowLikesThreshold SearchStopReason = "low_likes_threshold"
	StopReasonStagnant          SearchStopReason = "stagnant"
	StopReasonMaxItems          SearchStopReason = "max_items"
	StopReasonTimeout           SearchStopReason = "timeout"
	StopReasonRoundLimit        SearchStopReason = "round_limit"
	StopReasonCaptchaOrBlocked  SearchStopReason = "captcha_or_blocked"
)

const searchNotesAPIPath = "/search/notes"

// SearchDiagnostics 记录深度搜索的扫描统计与停止原因。
type SearchDiagnostics struct {
	ScannedCount int              `json:"scanned_count"`
	MatchedCount int              `json:"matched_count"`
	Rounds       int              `json:"rounds"`
	StopReason   SearchStopReason `json:"stop_reason,omitempty"`
}

// isExhaustedReason 仅在确认低赞长尾触达阈值或接口返回 has_more=false 时返回 true，
// 避免把网络卡顿、超时或风控中断误标为“已采完”。
func isExhaustedReason(reason SearchStopReason) bool {
	return reason == StopReasonLowLikesThreshold || reason == StopReasonNoMore
}

type searchNotesAPIResult struct {
	HasMoreKnown bool
	HasMore      bool
	Blocked      bool
	Code         int
	Msg          string
}

// parseSearchNotesAPIResponse 解析小红书搜索接口原始 JSON，提取 has_more 与风控/登录异常信号。
func parseSearchNotesAPIResponse(body []byte) searchNotesAPIResult {
	var payload struct {
		Success *bool  `json:"success"`
		Code    int    `json:"code"`
		Msg     string `json:"msg"`
		Data    *struct {
			HasMore *bool `json:"has_more"`
		} `json:"data"`
	}
	if err := json.Unmarshal(body, &payload); err != nil {
		return searchNotesAPIResult{}
	}

	res := searchNotesAPIResult{
		Code: payload.Code,
		Msg:  strings.TrimSpace(payload.Msg),
	}

	// 小红书常见未登录/验证码/频控业务码及文案提示
	blockedCodes := payload.Code == -100 || payload.Code == 300011 || payload.Code == 300012 || payload.Code == 300013 || payload.Code == 300015
	blockedMsg := (payload.Success != nil && !*payload.Success) && (strings.Contains(res.Msg, "验证") ||
		strings.Contains(res.Msg, "安全") ||
		strings.Contains(res.Msg, "频繁") ||
		strings.Contains(res.Msg, "登录") ||
		strings.Contains(res.Msg, "风险"))
	if blockedCodes || blockedMsg {
		res.Blocked = true
	}

	if payload.Data != nil && payload.Data.HasMore != nil {
		res.HasMoreKnown = true
		res.HasMore = *payload.Data.HasMore
	}
	return res
}

// searchNetworkObserver 通过 CDP 被动只读监听搜索接口响应，严禁拦截或改写请求。
type searchNetworkObserver struct {
	mu            sync.Mutex
	pending       map[proto.NetworkRequestID]string
	hasMoreKnown  bool
	hasMore       bool
	blocked       bool
	responseCount int
	lastCode      int
	lastMsg       string
}

func newSearchNetworkObserver() *searchNetworkObserver {
	return &searchNetworkObserver{
		pending: make(map[proto.NetworkRequestID]string),
	}
}

func (o *searchNetworkObserver) recordBody(body []byte) {
	parsed := parseSearchNotesAPIResponse(body)
	o.mu.Lock()
	defer o.mu.Unlock()
	o.responseCount++
	o.lastCode = parsed.Code
	o.lastMsg = parsed.Msg
	if parsed.Blocked {
		o.blocked = true
	}
	if parsed.HasMoreKnown {
		o.hasMoreKnown = true
		o.hasMore = parsed.HasMore
	}
}

func (o *searchNetworkObserver) markBlocked(status int, reason string) {
	o.mu.Lock()
	defer o.mu.Unlock()
	o.blocked = true
	o.lastCode = status
	o.lastMsg = reason
}

// resetPagination 切换筛选项时清掉筛选前的旧分页标记，保留风控拦截状态。
func (o *searchNetworkObserver) resetPagination() {
	if o == nil {
		return
	}
	o.mu.Lock()
	defer o.mu.Unlock()
	o.hasMoreKnown = false
	o.hasMore = true
}

func (o *searchNetworkObserver) isBlocked() bool {
	if o == nil {
		return false
	}
	o.mu.Lock()
	defer o.mu.Unlock()
	return o.blocked
}

func (o *searchNetworkObserver) hasMoreFalse() bool {
	if o == nil {
		return false
	}
	o.mu.Lock()
	defer o.mu.Unlock()
	return o.hasMoreKnown && !o.hasMore
}

func (o *searchNetworkObserver) snapshot() (responses int, hasMoreKnown bool, hasMore bool, blocked bool) {
	if o == nil {
		return 0, false, false, false
	}
	o.mu.Lock()
	defer o.mu.Unlock()
	return o.responseCount, o.hasMoreKnown, o.hasMore, o.blocked
}

// startSearchNetworkObserver 开启只读 CDP 网络事件监听，读取 /api/sns/web/v1/search/notes 的 has_more 与业务码。
func startSearchNetworkObserver(ctx context.Context, page *rod.Page) (*searchNetworkObserver, func()) {
	obs := newSearchNetworkObserver()
	if err := (proto.NetworkEnable{}).Call(page); err != nil {
		logrus.Warnf("启用搜索网络监听失败，将降级为计数器停止规则: %v", err)
		return obs, func() {}
	}

	listenCtx, cancel := context.WithCancel(ctx)
	listenPage := page.Context(listenCtx)
	waitEvents := listenPage.EachEvent(
		func(e *proto.NetworkResponseReceived) {
			if e.Response == nil || !strings.Contains(e.Response.URL, searchNotesAPIPath) {
				return
			}
			if e.Response.Status == 403 || e.Response.Status == 429 || e.Response.Status == 461 || e.Response.Status == 471 {
				obs.markBlocked(e.Response.Status, fmt.Sprintf("HTTP %d", e.Response.Status))
				return
			}
			obs.mu.Lock()
			obs.pending[e.RequestID] = e.Response.URL
			obs.mu.Unlock()
		},
		func(e *proto.NetworkLoadingFinished) {
			obs.mu.Lock()
			reqURL, matched := obs.pending[e.RequestID]
			if matched {
				delete(obs.pending, e.RequestID)
			}
			obs.mu.Unlock()
			if !matched {
				return
			}

			// 放入独立 goroutine 异步读取响应体，避免在 EachEvent 回调中同步发 CDP 请求导致阻塞或漏事件。
			go func(reqID proto.NetworkRequestID, targetURL string) {
				bodyRes, err := (proto.NetworkGetResponseBody{RequestID: reqID}).Call(
					page.Context(listenCtx).Timeout(3 * time.Second),
				)
				if err != nil || bodyRes == nil {
					logrus.Debugf("读取搜索接口响应体失败 (%s): %v", targetURL, err)
					return
				}
				raw := []byte(bodyRes.Body)
				if bodyRes.Base64Encoded {
					decoded, decErr := base64.StdEncoding.DecodeString(bodyRes.Body)
					if decErr != nil {
						logrus.Debugf("Base64 解码搜索响应体失败 (%s): %v", targetURL, decErr)
						return
					}
					raw = decoded
				}
				obs.recordBody(raw)
			}(e.RequestID, reqURL)
		},
	)
	go waitEvents()
	return obs, cancel
}

// updateScrollCounters 严格解耦“无新卡片加载（stagnant）”与“有新卡片但无达标笔记（noMatchScrolls）”。
func updateScrollCounters(
	stagnant, noMatchScrolls int,
	added, matchingAdded int,
	minLikes, stopAfterNoMatchScrolls, seenCount, maxItems int,
) (nextStagnant, nextNoMatch int, stopReason SearchStopReason) {
	nextStagnant = stagnant
	nextNoMatch = noMatchScrolls

	if added == 0 {
		// 本轮未加载出任何新卡片，只记加载停滞，不累加低赞计数
		nextStagnant++
	} else {
		nextStagnant = 0
		if minLikes > 0 {
			if matchingAdded == 0 {
				nextNoMatch++
			} else {
				nextNoMatch = 0
			}
		}
	}

	if maxItems > 0 && seenCount >= maxItems {
		return nextStagnant, nextNoMatch, StopReasonMaxItems
	}
	if minLikes > 0 && nextNoMatch >= stopAfterNoMatchScrolls {
		return nextStagnant, nextNoMatch, StopReasonLowLikesThreshold
	}
	if nextStagnant >= maxStagnantScrolls {
		return nextStagnant, nextNoMatch, StopReasonStagnant
	}
	return nextStagnant, nextNoMatch, ""
}

func (s *SearchAction) Search(ctx context.Context, keyword string, filters ...FilterOption) ([]Feed, error) {
	feeds, _, _, err := s.search(ctx, keyword, 0, 0, 0, filters...)
	return feeds, err
}

// SearchDeep 搜索并通过滚动继续收集后续结果。maxItems 是安全上限。
// minLikes > 0 时，只返回达到点赞阈值的笔记；连续 stopAfterNoMatchScrolls 次有效滚动
// 都没有发现新的达标笔记时停止，避免为了低赞长尾继续深挖。
func (s *SearchAction) SearchDeep(ctx context.Context, keyword string, maxItems, minLikes, stopAfterNoMatchScrolls int, filters ...FilterOption) ([]Feed, bool, SearchDiagnostics, error) {
	if maxItems <= 0 {
		maxItems = defaultSearchMaxItems
	}
	if stopAfterNoMatchScrolls <= 0 {
		stopAfterNoMatchScrolls = defaultStopNoMatchScrolls
	}
	return s.search(ctx, keyword, maxItems, minLikes, stopAfterNoMatchScrolls, filters...)
}

func (s *SearchAction) search(ctx context.Context, keyword string, maxItems, minLikes, stopAfterNoMatchScrolls int, filters ...FilterOption) ([]Feed, bool, SearchDiagnostics, error) {
	pending, err := collectFilters(filters)
	if err != nil {
		return nil, false, SearchDiagnostics{}, err
	}

	timeout := 60 * time.Second
	if maxItems > 0 {
		timeout = deepSearchPageTimeout
	}
	page := s.page.Context(ctx).Timeout(timeout)

	observer, stopObserver := startSearchNetworkObserver(ctx, page)
	defer stopObserver()

	searchURL := makeSearchURL(keyword)
	page.MustNavigate(searchURL)
	page.MustWaitLoad()
	waitFeedsLoaded(page, 20*time.Second)
	humanize.Delay(ctx, humanize.AfterNavigate)

	if checkSearchBlocked(page) || observer.isBlocked() {
		diag := SearchDiagnostics{StopReason: StopReasonCaptchaOrBlocked}
		return []Feed{}, false, diag, nil
	}

	if len(pending) > 0 {
		if err := applySearchFilters(ctx, page, pending, observer); err != nil {
			return nil, false, SearchDiagnostics{}, err
		}
	}

	if checkSearchBlocked(page) || observer.isBlocked() {
		diag := SearchDiagnostics{StopReason: StopReasonCaptchaOrBlocked}
		return []Feed{}, false, diag, nil
	}

	first, err := readCurrentFeeds(page)
	if err != nil {
		return nil, false, SearchDiagnostics{}, err
	}
	if maxItems == 0 {
		notes := onlyNotes(first)
		diag := SearchDiagnostics{ScannedCount: len(notes), MatchedCount: len(notes)}
		return notes, false, diag, nil
	}

	seen := make(map[string]Feed, maxItems)
	order := make([]string, 0, maxItems)
	addBatch := func(batch []Feed) (int, int) {
		added := 0
		matchingAdded := 0
		for _, f := range onlyNotes(batch) {
			if f.ID == "" {
				continue
			}
			if _, ok := seen[f.ID]; ok {
				// 刷新互动数据/token，但保持第一次出现的顺序。
				seen[f.ID] = f
				continue
			}
			seen[f.ID] = f
			order = append(order, f.ID)
			added++
			if minLikes <= 0 || parseSearchCount(f.NoteCard.InteractInfo.LikedCount) >= minLikes {
				matchingAdded++
			}
			if len(seen) >= maxItems {
				break
			}
		}
		return added, matchingAdded
	}
	addBatch(first)

	stagnant := 0
	noMatchScrolls := 0
	roundsExecuted := 0
	var stopReason SearchStopReason
	softDeadline := time.Now().Add(deepSearchSoftBudget)

	if len(seen) >= maxItems {
		stopReason = StopReasonMaxItems
	}

	for round := 0; round < maxSearchScrollRounds && stopReason == ""; round++ {
		if ctx.Err() != nil || time.Now().After(softDeadline) {
			stopReason = StopReasonTimeout
			break
		}
		if checkSearchBlocked(page) || observer.isBlocked() {
			stopReason = StopReasonCaptchaOrBlocked
			break
		}

		if err := scrollSearchToBottom(page); err != nil {
			logrus.Warnf("搜索深度滚动失败: %v", err)
			stopReason = StopReasonStagnant
			break
		}
		humanize.Delay(ctx, humanize.BetweenScroll)

		// 动态轮询等待本轮新卡片注水；若超过 2s 仍无新增，尝试小幅上滚再滚到底触发懒加载。
		roundAdded := 0
		roundMatchingAdded := 0
		retriedScroll := false
		waitStart := time.Now()
		waitDeadline := waitStart.Add(dynamicScrollWaitTimeout)

		for {
			batch, readErr := readCurrentFeeds(page)
			if readErr == nil {
				added, matchingAdded := addBatch(batch)
				roundAdded += added
				roundMatchingAdded += matchingAdded
				if roundAdded > 0 {
					break
				}
			}
			if checkSearchBlocked(page) || observer.isBlocked() {
				stopReason = StopReasonCaptchaOrBlocked
				break
			}
			if ctx.Err() != nil || time.Now().After(softDeadline) {
				stopReason = StopReasonTimeout
				break
			}
			if !retriedScroll && time.Since(waitStart) >= dynamicScrollRetryTrigger {
				retriedScroll = true
				_ = retrySearchLazyScroll(page)
			}
			if time.Now().After(waitDeadline) {
				break
			}
			time.Sleep(dynamicScrollPollInterval)
		}

		if stopReason != "" {
			break
		}

		roundsExecuted++
		if roundAdded == 0 && observer.hasMoreFalse() {
			stopReason = StopReasonNoMore
			break
		}
		stagnant, noMatchScrolls, stopReason = updateScrollCounters(
			stagnant, noMatchScrolls,
			roundAdded, roundMatchingAdded,
			minLikes, stopAfterNoMatchScrolls, len(seen), maxItems,
		)
	}

	if stopReason == "" {
		if len(seen) >= maxItems {
			stopReason = StopReasonMaxItems
		} else {
			stopReason = StopReasonRoundLimit
		}
	}

	feeds := make([]Feed, 0, len(order))
	for _, id := range order {
		f := seen[id]
		if minLikes > 0 && parseSearchCount(f.NoteCard.InteractInfo.LikedCount) < minLikes {
			continue
		}
		feeds = append(feeds, f)
	}

	exhausted := isExhaustedReason(stopReason)
	diag := SearchDiagnostics{
		ScannedCount: len(seen),
		MatchedCount: len(feeds),
		Rounds:       roundsExecuted,
		StopReason:   stopReason,
	}
	apiResponses, hasMoreKnown, hasMoreVal, apiBlocked := observer.snapshot()
	if apiResponses == 0 {
		logrus.Warnf("未捕获到搜索接口网络响应，本次使用计数器规则判定停止原因")
	}
	logrus.Infof("深度搜索完成: keyword=%q, rounds=%d, scanned=%d, matched=%d, stop_reason=%s, exhausted=%v, api_responses=%d, has_more_known=%v, has_more=%v, api_blocked=%v",
		keyword, diag.Rounds, diag.ScannedCount, diag.MatchedCount, diag.StopReason, exhausted, apiResponses, hasMoreKnown, hasMoreVal, apiBlocked)

	return feeds, exhausted, diag, nil
}

// parseSearchCount 将小红书互动数字字符串解析为非负整数。
//
// 必须先剥离末尾 "+" 再识别单位后缀，否则 "10万+" 会因 "+" 在末尾导致单位未命中，
// 进而使后续浮点数解析失败并返回 0，造成高赞爆款笔记被阈值误过滤。
func parseSearchCount(raw string) int {
	s := strings.TrimSpace(strings.ReplaceAll(raw, ",", ""))
	if s == "" {
		return 0
	}
	s = strings.TrimSpace(strings.TrimSuffix(s, "+"))
	if s == "" {
		return 0
	}

	multiplier := 1.0
	lower := strings.ToLower(s)
	switch {
	case strings.HasSuffix(s, "亿"):
		multiplier = 100000000
		s = strings.TrimSpace(strings.TrimSuffix(s, "亿"))
	case strings.HasSuffix(s, "万"):
		multiplier = 10000
		s = strings.TrimSpace(strings.TrimSuffix(s, "万"))
	case strings.HasSuffix(lower, "w"):
		multiplier = 10000
		s = strings.TrimSpace(s[:len(s)-1])
	case strings.HasSuffix(s, "千"):
		multiplier = 1000
		s = strings.TrimSpace(strings.TrimSuffix(s, "千"))
	case strings.HasSuffix(lower, "k"):
		multiplier = 1000
		s = strings.TrimSpace(s[:len(s)-1])
	}

	n, err := strconv.ParseFloat(s, 64)
	if err != nil || math.IsNaN(n) || math.IsInf(n, 0) || n < 0 {
		return 0
	}
	return int(math.Round(n * multiplier))
}

func readCurrentFeeds(page *rod.Page) ([]Feed, error) {
	result, err := page.Eval(`() => {
		const feeds = window.__INITIAL_STATE__?.search?.feeds;
		const data = feeds ? (feeds.value !== undefined ? feeds.value : feeds._value) : null;
		return data ? JSON.stringify(data) : "";
	}`)
	if err != nil {
		return nil, fmt.Errorf("failed to read search feeds: %w", err)
	}
	raw := result.Value.Str()
	if raw == "" {
		return nil, errors.ErrNoFeeds
	}
	var feeds []Feed
	if err := json.Unmarshal([]byte(raw), &feeds); err != nil {
		return nil, fmt.Errorf("failed to unmarshal feeds: %w", err)
	}
	return feeds, nil
}

// feedIDsJS 读当前结果集的 id 列表，用来判断数据有没有换一批。
const feedIDsJS = `() => {
	const f = window.__INITIAL_STATE__?.search?.feeds;
	const v = f ? (f.value !== undefined ? f.value : f._value) : null;
	return v ? v.map(x => x.id).join(",") : "";
}`

func readFeedIDs(page *rod.Page) string {
	res, err := page.Eval(feedIDsJS)
	if err != nil {
		return ""
	}
	return res.Value.Str()
}

// waitFeedsLoaded 等首屏搜索结果注水进 __INITIAL_STATE__.search.feeds。
//
// 不能用 MustWaitStable：搜索页有信息流和图片懒加载，DOM 一直在变、等不到静止，
// 60s deadline 会整个耗在这一步。
//
// 也不能只判断 __INITIAL_STATE__ !== undefined：导航刚发起时它还是上一页的对象，
// 条件立刻为真，于是读到上一页的 feeds——和下面 waitFeedsChanged 记的是同一个坑。
//
// 超时不报错：把判定交给后面统一的 ErrNoFeeds，与 feeds.go 里等注水的做法一致。
func waitFeedsLoaded(page *rod.Page, timeout time.Duration) {
	deadline := time.Now().Add(timeout)
	for time.Now().Before(deadline) {
		if readFeedIDs(page) != "" {
			return
		}
		time.Sleep(300 * time.Millisecond)
	}
	logrus.Warnf("等待搜索结果加载超时（%s）", timeout)
}

// waitFeedsChanged 等筛选后的数据到位。
//
// 点完筛选项之后不能立刻读结果：站点是先把 feeds 清空、再灌入新数据，
// 中间这段时间读到的要么是空，要么还是筛选前那一批。
// 超时不报错：若所选筛选结果与之前恰好相同，或网络偏慢，由后续稳定性检查兜底。
func waitFeedsChanged(ctx context.Context, page *rod.Page, before string, label string, timeout time.Duration) {
	deadline := time.Now().Add(timeout)
	for time.Now().Before(deadline) {
		if ctx.Err() != nil {
			return
		}
		if now := readFeedIDs(page); now != "" && now != before {
			return
		}
		time.Sleep(300 * time.Millisecond)
	}
	logrus.Warnf("点击筛选项「%s」后等待结果刷新超时（%s），可能数据未变或仍在加载", label, timeout)
}

// waitFeedsSettled 全部筛选点击完成后，等待连续两次相隔 500ms 读到相同且非空的 feed 列表，
// 防止最后一个异步响应尚未写回就提前进入采集循环。
func waitFeedsSettled(ctx context.Context, page *rod.Page, timeout time.Duration) {
	deadline := time.Now().Add(timeout)
	last := readFeedIDs(page)
	for time.Now().Before(deadline) {
		if ctx.Err() != nil {
			return
		}
		time.Sleep(500 * time.Millisecond)
		now := readFeedIDs(page)
		if now != "" && now == last {
			return
		}
		last = now
	}
	logrus.Warnf("筛选结果稳定性检查超时（%s），继续当前结果", timeout)
}

// ensureFilterPanelOpen 确保筛选悬停面板处于展开且可命中状态；若因页面刷新而收起则重新悬停。
func ensureFilterPanelOpen(ctx context.Context, page *rod.Page) error {
	panel, err := page.Timeout(1 * time.Second).Element("div.filter-panel")
	if err == nil && panel != nil {
		if shape, sErr := panel.Shape(); sErr == nil && len(shape.Quads) > 0 {
			return nil
		}
	}

	filterButton, err := page.Element("div.filter")
	if err != nil {
		return fmt.Errorf("未找到筛选按钮: %w", err)
	}
	if err := humanize.Hover(filterButton); err != nil {
		return fmt.Errorf("悬停筛选按钮失败: %w", err)
	}
	humanize.Delay(ctx, humanize.BeforeClick)

	deadline := time.Now().Add(5 * time.Second)
	for time.Now().Before(deadline) {
		if ctx.Err() != nil {
			return ctx.Err()
		}
		p, pErr := page.Timeout(800 * time.Millisecond).Element("div.filter-panel")
		if pErr == nil && p != nil {
			if shape, sErr := p.Shape(); sErr == nil && len(shape.Quads) > 0 {
				return nil
			}
		}
		time.Sleep(200 * time.Millisecond)
	}
	return fmt.Errorf("筛选面板展开超时")
}

// applySearchFilters 逐个应用筛选项：每点一项就等待该次结果刷新，消除多筛选连点竞态。
func applySearchFilters(ctx context.Context, page *rod.Page, pending []pendingFilter, observer *searchNetworkObserver) error {
	for _, pf := range pending {
		if err := ensureFilterPanelOpen(ctx, page); err != nil {
			return err
		}
		option, err := findFilterOption(page, pf)
		if err != nil {
			return err
		}
		if cls, cErr := option.Attribute("class"); cErr == nil && cls != nil {
			if slices.Contains(strings.Fields(*cls), "active") {
				logrus.Debugf("筛选项「%s=%s」已处于选中态，跳过点击", pf.group, pf.option)
				continue
			}
		}

		before := readFeedIDs(page)
		observer.resetPagination()
		humanize.Delay(ctx, humanize.BeforeClick)
		if err := humanize.ClickNoWait(option); err != nil {
			return fmt.Errorf("点击筛选选项「%s」失败: %w", pf.option, err)
		}
		waitFeedsChanged(ctx, page, before, fmt.Sprintf("%s=%s", pf.group, pf.option), 8*time.Second)
	}

	_ = humanize.MoveTo(page, proto.Point{X: 40, Y: 180})
	waitFeedsSettled(ctx, page, 5*time.Second)
	return nil
}

// scrollSearchToBottom 推进搜索结果主滚动容器到底部以触发下一页加载。
func scrollSearchToBottom(page *rod.Page) error {
	_, err := page.Eval(`() => {
		const el = document.scrollingElement || document.documentElement;
		el.scrollTop = el.scrollHeight;
		window.dispatchEvent(new Event('scroll'));
		return el.scrollTop;
	}`)
	return err
}

// retrySearchLazyScroll 在懒加载未触发时小幅上滚再回到底部，重新激活交叉观察器。
func retrySearchLazyScroll(page *rod.Page) error {
	_, err := page.Eval(`() => {
		const el = document.scrollingElement || document.documentElement;
		el.scrollTop = Math.max(0, el.scrollTop - 320);
		window.dispatchEvent(new Event('scroll'));
	}`)
	if err != nil {
		return err
	}
	time.Sleep(120 * time.Millisecond)
	return scrollSearchToBottom(page)
}

// checkSearchBlocked 检查当前是否跳往登录/验证码页或出现拦截弹窗。
func checkSearchBlocked(page *rod.Page) bool {
	res, err := page.Eval(`() => {
		const href = (window.location && window.location.href) || "";
		if (href.includes("/website-login/captcha") || href.includes("/login")) {
			return "url";
		}
		if (document.querySelector(".captcha-container, .red-captcha, #red-captcha, .verify-container, .blocked-wrapper, .access-wrapper")) {
			return "dom";
		}
		return "";
	}`)
	if err != nil {
		return false
	}
	return res.Value.Str() != ""
}

// findFilterOption 在筛选面板里定位一个选项：按标签找到组，再在组内按文本找选项。
//
// 全程不用序号。同一个选项在面板里可能渲染成多个 div.tags（数量随视口而变，
// 且首项是否重复各组不一致），下标对不齐；早前用 div.tags:nth-child(N) 会选错项。
// 多份重复的位置尺寸完全相同，取第一个点下去落在同一处。
//
// 作用域必须限定在 div.filter-panel 内且只认 div.tags：页面别处存在同文本的
// 可见元素（顶部频道栏的「图文」「视频」、标签「综合」），放宽会点错地方。
func findFilterOption(page *rod.Page, pf pendingFilter) (*rod.Element, error) {
	groups, err := page.Elements("div.filter-panel div.filters")
	if err != nil {
		return nil, fmt.Errorf("读取筛选面板失败: %w", err)
	}

	for _, group := range groups {
		// 组标签是 div.filters 下的直接子 span
		label, err := group.Element(":scope > span")
		if err != nil {
			continue
		}
		text, err := label.Text()
		if err != nil || strings.TrimSpace(text) != pf.group {
			continue
		}

		options, err := group.Elements("div.tags")
		if err != nil {
			return nil, fmt.Errorf("读取「%s」的选项失败: %w", pf.group, err)
		}

		var available []string
		var fallback *rod.Element
		for _, opt := range options {
			t, err := opt.Text()
			if err != nil {
				continue
			}
			t = strings.TrimSpace(t)
			if t == pf.option {
				if shape, sErr := opt.Shape(); sErr == nil && len(shape.Quads) > 0 {
					return opt, nil
				}
				if fallback == nil {
					fallback = opt
				}
				continue
			}
			available = append(available, t)
		}
		if fallback != nil {
			return fallback, nil
		}
		return nil, fmt.Errorf("「%s」里没有选项「%s」，页面上是：%s",
			pf.group, pf.option, strings.Join(available, "、"))
	}

	return nil, fmt.Errorf("筛选面板里没有「%s」这一组", pf.group)
}

func makeSearchURL(keyword string) string {

	values := url.Values{}
	values.Set("keyword", keyword)
	values.Set("source", "web_explore_feed")

	//https://www.xiaohongshu.com/search_result?keyword=%25E7%258E%258B%25E5%25AD%2590&source=web_search_result_notes
	//https://www.xiaohongshu.com/search_result?keyword=%25E7%258E%258B%25E5%25AD%2590&source=web_explore_feed
	return fmt.Sprintf("https://www.xiaohongshu.com/search_result?%s", values.Encode())
}
