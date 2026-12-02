package xiaohongshu

import (
	"testing"

	"github.com/stretchr/testify/require"
)

func TestCollectFilters(t *testing.T) {
	t.Run("只展开非空字段", func(t *testing.T) {
		pending, err := collectFilters([]FilterOption{{
			NoteType:    "图文",
			PublishTime: "一天内",
		}})
		require.NoError(t, err)
		require.Equal(t, []pendingFilter{
			{group: "笔记类型", option: "图文"},
			{group: "发布时间", option: "一天内"},
		}, pending)
	})

	t.Run("五个字段全给", func(t *testing.T) {
		pending, err := collectFilters([]FilterOption{{
			SortBy:      "最新",
			NoteType:    "视频",
			PublishTime: "一周内",
			SearchScope: "已关注",
			Location:    "同城",
		}})
		require.NoError(t, err)
		require.Len(t, pending, 5)
		require.Equal(t, pendingFilter{group: "排序依据", option: "最新"}, pending[0])
		require.Equal(t, pendingFilter{group: "位置距离", option: "同城"}, pending[4])
	})

	t.Run("全空则无待应用项", func(t *testing.T) {
		pending, err := collectFilters([]FilterOption{{}})
		require.NoError(t, err)
		require.Empty(t, pending)
	})

	t.Run("非法取值在打开页面之前就报错", func(t *testing.T) {
		_, err := collectFilters([]FilterOption{{NoteType: "不存在的类型"}})
		require.Error(t, err)
		// 错误里要带上可选值，调用方才知道该怎么改
		require.Contains(t, err.Error(), "笔记类型")
		require.Contains(t, err.Error(), "图文")
	})

	t.Run("取值不能跨组", func(t *testing.T) {
		// 「视频」是笔记类型的选项，不能当排序依据
		_, err := collectFilters([]FilterOption{{SortBy: "视频"}})
		require.Error(t, err)
		require.Contains(t, err.Error(), "排序依据")
	})
}

// TestFilterGroupsCoverFilterOption 组表必须覆盖 FilterOption 的每个字段，
// 否则以后新增字段会被静默忽略。
func TestFilterGroupsCoverFilterOption(t *testing.T) {
	all := FilterOption{
		SortBy:      "综合",
		NoteType:    "不限",
		PublishTime: "不限",
		SearchScope: "不限",
		Location:    "不限",
	}

	pending, err := collectFilters([]FilterOption{all})
	require.NoError(t, err)
	require.Len(t, pending, 5, "组表漏了 FilterOption 的字段")

	for _, g := range filterGroups {
		require.NotEmpty(t, g.label)
		require.NotEmpty(t, g.allowed, "%s 没有合法取值清单", g.label)
		require.NotNil(t, g.pick, "%s 没有取值函数", g.label)
	}
}

func TestParseSearchCount(t *testing.T) {
	cases := []struct {
		raw  string
		want int
	}{
		{raw: "", want: 0},
		{raw: "99", want: 99},
		{raw: "1,234", want: 1234},
		{raw: "1.2千", want: 1200},
		{raw: "1.5k", want: 1500},
		{raw: "1.5K", want: 1500},
		{raw: "1.2万", want: 12000},
		{raw: "1.2w", want: 12000},
		{raw: "1.2W", want: 12000},
		{raw: "10万+", want: 100000},
		{raw: "10w+", want: 100000},
		{raw: "100+", want: 100},
		{raw: "1.1亿", want: 110000000},
		{raw: "1.13万", want: 11300},
		{raw: "赞", want: 0},
		{raw: "抢首评", want: 0},
		{raw: " 3 ", want: 3},
		{raw: "-5", want: 0},
		{raw: "NaN", want: 0},
		{raw: "Inf", want: 0},
	}

	for _, tc := range cases {
		t.Run(tc.raw, func(t *testing.T) {
			require.Equal(t, tc.want, parseSearchCount(tc.raw))
		})
	}
}

func TestUpdateScrollCountersAndStopReason(t *testing.T) {
	t.Run("加载停滞不累加低赞计数，达到5次报stagnant且exhausted为false", func(t *testing.T) {
		stagnant, noMatch := 0, 2
		var reason SearchStopReason
		for i := 0; i < 4; i++ {
			stagnant, noMatch, reason = updateScrollCounters(stagnant, noMatch, 0, 0, 100, 5, 50, 3000)
			require.Equal(t, i+1, stagnant)
			require.Equal(t, 2, noMatch)
			require.Empty(t, reason)
		}
		stagnant, noMatch, reason = updateScrollCounters(stagnant, noMatch, 0, 0, 100, 5, 50, 3000)
		require.Equal(t, 5, stagnant)
		require.Equal(t, 2, noMatch)
		require.Equal(t, StopReasonStagnant, reason)
		require.False(t, isExhaustedReason(reason))
	})

	t.Run("有新卡片但无达标笔记时清零stagnant并累加noMatch", func(t *testing.T) {
		stagnant, noMatch, reason := updateScrollCounters(4, 0, 10, 0, 100, 5, 60, 3000)
		require.Equal(t, 0, stagnant)
		require.Equal(t, 1, noMatch)
		require.Empty(t, reason)

		for i := 1; i < 4; i++ {
			stagnant, noMatch, reason = updateScrollCounters(stagnant, noMatch, 10, 0, 100, 5, 60+i*10, 3000)
			require.Empty(t, reason)
		}
		stagnant, noMatch, reason = updateScrollCounters(stagnant, noMatch, 10, 0, 100, 5, 100, 3000)
		require.Equal(t, 5, noMatch)
		require.Equal(t, StopReasonLowLikesThreshold, reason)
		require.True(t, isExhaustedReason(reason))
	})

	t.Run("穿插达标笔记时noMatch清零", func(t *testing.T) {
		stagnant, noMatch, reason := updateScrollCounters(2, 4, 8, 1, 100, 5, 70, 3000)
		require.Equal(t, 0, stagnant)
		require.Equal(t, 0, noMatch)
		require.Empty(t, reason)
	})

	t.Run("连续4次卡顿再连续4次低赞不会提前误停", func(t *testing.T) {
		stagnant, noMatch := 0, 0
		var reason SearchStopReason
		for i := 0; i < 4; i++ {
			stagnant, noMatch, reason = updateScrollCounters(stagnant, noMatch, 0, 0, 100, 5, 20, 3000)
			require.Empty(t, reason)
		}
		for i := 0; i < 4; i++ {
			stagnant, noMatch, reason = updateScrollCounters(stagnant, noMatch, 5, 0, 100, 5, 25+i*5, 3000)
			require.Empty(t, reason)
		}
		require.Equal(t, 0, stagnant)
		require.Equal(t, 4, noMatch)
	})

	t.Run("达到maxItems返回max_items且exhausted为false", func(t *testing.T) {
		_, _, reason := updateScrollCounters(0, 0, 10, 2, 100, 5, 3000, 3000)
		require.Equal(t, StopReasonMaxItems, reason)
		require.False(t, isExhaustedReason(reason))
	})
}

func TestParseSearchNotesAPIResponse(t *testing.T) {
	t.Run("正常解析has_more=true", func(t *testing.T) {
		res := parseSearchNotesAPIResponse([]byte(`{"success":true,"code":0,"msg":"成功","data":{"has_more":true,"items":[]}}`))
		require.True(t, res.HasMoreKnown)
		require.True(t, res.HasMore)
		require.False(t, res.Blocked)
	})

	t.Run("正常解析has_more=false", func(t *testing.T) {
		res := parseSearchNotesAPIResponse([]byte(`{"success":true,"code":0,"msg":"成功","data":{"has_more":false,"items":[]}}`))
		require.True(t, res.HasMoreKnown)
		require.False(t, res.HasMore)
		require.False(t, res.Blocked)
	})

	t.Run("识别风控与未登录业务码", func(t *testing.T) {
		res1 := parseSearchNotesAPIResponse([]byte(`{"success":false,"code":-100,"msg":"登录已过期"}`))
		require.True(t, res1.Blocked)

		res2 := parseSearchNotesAPIResponse([]byte(`{"success":false,"code":300011,"msg":"访问频繁"}`))
		require.True(t, res2.Blocked)

		res3 := parseSearchNotesAPIResponse([]byte(`{"success":false,"code":999,"msg":"触发安全验证，请稍候"}`))
		require.True(t, res3.Blocked)
	})

	t.Run("非法JSON安全降级", func(t *testing.T) {
		res := parseSearchNotesAPIResponse([]byte(`not-json`))
		require.False(t, res.HasMoreKnown)
		require.False(t, res.Blocked)
	})
}

func TestSearchNetworkObserverState(t *testing.T) {
	obs := newSearchNetworkObserver()
	obs.recordBody([]byte(`{"success":true,"code":0,"data":{"has_more":false}}`))
	require.True(t, obs.hasMoreFalse())
	require.False(t, obs.isBlocked())
	require.True(t, isExhaustedReason(StopReasonNoMore))

	obs.markBlocked(461, "HTTP 461")
	obs.resetPagination()
	require.False(t, obs.hasMoreFalse(), "切换筛选后应重置旧分页状态")
	require.True(t, obs.isBlocked(), "重置分页不应清除风控拦截标记")
}
