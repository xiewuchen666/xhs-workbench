package main

import (
	"flag"
	"io"
	"os"
	"path/filepath"

	"github.com/gin-gonic/gin"
	"github.com/sirupsen/logrus"
	"github.com/xpzouying/xiaohongshu-mcp/browser"
	"github.com/xpzouying/xiaohongshu-mcp/configs"
	"github.com/xpzouying/xiaohongshu-mcp/cookies"
)

// version 构建版本号，发布时通过 -ldflags "-X main.version=vX.Y.Z" 注入。
var version = "dev"

// initLogOutput 配置 logrus 与 gin 的输出，支持同时写入控制台与本地日志文件。
func initLogOutput(logFile string) func() {
	logrus.SetFormatter(&logrus.TextFormatter{FullTimestamp: true})
	if logFile == "" {
		return func() {}
	}
	if err := os.MkdirAll(filepath.Dir(logFile), 0o755); err != nil {
		logrus.Warnf("创建日志目录失败，仅输出到控制台: %v", err)
		return func() {}
	}
	f, err := os.OpenFile(logFile, os.O_CREATE|os.O_WRONLY|os.O_APPEND, 0o644)
	if err != nil {
		logrus.Warnf("打开日志文件失败，仅输出到控制台: %v", err)
		return func() {}
	}
	mw := io.MultiWriter(os.Stderr, f)
	logrus.SetOutput(mw)
	gin.DefaultWriter = mw
	gin.DefaultErrorWriter = mw
	return func() {
		_ = f.Close()
	}
}

func main() {
	var (
		headless bool
		port     string
		token    string
		logFile  string
	)
	flag.BoolVar(&headless, "headless", true, "是否无头模式")
	flag.StringVar(&port, "port", ":18060", "端口")
	flag.StringVar(&token, "token", "", "鉴权 Token，留空则读取 AUTH_TOKEN")
	flag.StringVar(&logFile, "log-file", "", "日志文件路径，留空则读取 XHS_MCP_LOG_FILE")
	flag.Parse()
	if token == "" {
		token = os.Getenv("AUTH_TOKEN")
	}
	if logFile == "" {
		logFile = os.Getenv("XHS_MCP_LOG_FILE")
	}
	closeLog := initLogOutput(logFile)
	defer closeLog()

	logrus.Infof("xiaohongshu-mcp version: %s", version)

	// 只用内置浏览器。启动时就备好，缺它直接退出，不拖到第一个请求才失败。
	binPath, err := browser.EnsureBrowser()
	if err != nil {
		logrus.Fatalf("%v", err)
	}
	logrus.Infof("using browser binary: %s", binPath)

	configs.InitHeadless(headless)
	// 入口层解析出 seed 和代理，经 configs 透传给浏览器工厂。
	// seed 取值：环境变量 > 会话文件 > 新生成并写回，保证同一账号每次启动一致。
	configs.SetFingerprintSeed(configs.ResolveFingerprintSeed(
		cookies.NewLoadCookie(cookies.GetCookiesFilePath())))
	configs.SetProxy(configs.ProxyFromEnv())

	// 初始化服务
	xiaohongshuService := NewXiaohongshuService()

	// 创建并启动应用服务器
	appServer := NewAppServer(xiaohongshuService, token)
	if err := appServer.Start(port); err != nil {
		logrus.Fatalf("failed to run server: %v", err)
	}
}
