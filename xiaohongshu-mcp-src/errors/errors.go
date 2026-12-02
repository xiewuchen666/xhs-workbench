package errors

import "errors"

var ErrNoFeeds = errors.New("没有捕获到 feeds 数据")
var ErrNoFeedDetail = errors.New("没有捕获到 feed 详情数据")
var ErrBrowserBusy = errors.New("浏览器实例正忙，请稍候再试")
