package main

import (
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"testing"
	"time"

	"github.com/gin-gonic/gin"
	"github.com/stretchr/testify/require"
	xhserrors "github.com/xpzouying/xiaohongshu-mcp/errors"
)

func TestAcquireBrowserImmediateBusy(t *testing.T) {
	svc := NewXiaohongshuService()

	release, err := svc.acquireBrowser(context.Background(), 0)
	require.NoError(t, err)
	defer release()

	_, err = svc.acquireBrowser(context.Background(), 0)
	require.ErrorIs(t, err, xhserrors.ErrBrowserBusy)
}

func TestAcquireBrowserQueueAndSuccess(t *testing.T) {
	svc := NewXiaohongshuService()

	release1, err := svc.acquireBrowser(context.Background(), 0)
	require.NoError(t, err)

	go func() {
		time.Sleep(50 * time.Millisecond)
		release1()
	}()

	release2, err := svc.acquireBrowser(context.Background(), 500*time.Millisecond)
	require.NoError(t, err)
	release2()
}

func TestAcquireBrowserQueueTimeout(t *testing.T) {
	svc := NewXiaohongshuService()

	release, err := svc.acquireBrowser(context.Background(), 0)
	require.NoError(t, err)
	defer release()

	_, err = svc.acquireBrowser(context.Background(), 40*time.Millisecond)
	require.ErrorIs(t, err, xhserrors.ErrBrowserBusy)
}

func TestLoginWaitingBlocksConcurrentBrowser(t *testing.T) {
	svc := NewXiaohongshuService()

	seq := svc.logins.start(func() {})
	t.Cleanup(func() {
		svc.logins.finish(seq)
	})

	status, err := svc.CheckLoginStatus(context.Background())
	require.NoError(t, err)
	require.False(t, status.IsLoggedIn)

	_, err = svc.acquireBrowser(context.Background(), 0)
	require.ErrorIs(t, err, xhserrors.ErrBrowserBusy)

	svc.logins.stopActive()
	release, err := svc.acquireBrowser(context.Background(), 0)
	require.NoError(t, err)
	release()
}

func TestRespondServiceErrorBrowserBusy(t *testing.T) {
	gin.SetMode(gin.TestMode)
	w := httptest.NewRecorder()
	c, _ := gin.CreateTestContext(w)
	c.Request = httptest.NewRequest(http.MethodPost, "/api/v1/feeds/search/deep", nil)

	respondServiceError(c, "SEARCH_FEEDS_DEEP_FAILED", "深度搜索Feeds失败", xhserrors.ErrBrowserBusy)

	require.Equal(t, http.StatusConflict, w.Code)
	var body ErrorResponse
	require.NoError(t, json.Unmarshal(w.Body.Bytes(), &body))
	require.Equal(t, "BROWSER_BUSY", body.Code)
	require.Equal(t, "正在执行其他采集任务，请稍候", body.Error)
}
