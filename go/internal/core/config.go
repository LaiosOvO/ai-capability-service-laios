package core

import (
	"os"
	"sync"

	"github.com/joho/godotenv"
)

// Config 全局只读配置。
type Config struct {
	GLMAPIKey     string
	GLMBaseURL    string
	GLMModel      string
	GitHubToken   string
	ExtensionsDir string
}

var (
	cfg     *Config
	cfgOnce sync.Once
)

func GetConfig() *Config {
	cfgOnce.Do(func() {
		// 不报错；找不到 .env 就用环境变量。
		_ = godotenv.Load(".env", "../.env")
		cfg = &Config{
			GLMAPIKey:     os.Getenv("GLM_API_KEY"),
			GLMBaseURL:    getEnvDefault("GLM_BASE_URL", "https://open.bigmodel.cn/api/coding/paas/v4"),
			GLMModel:      getEnvDefault("GLM_MODEL", "glm-4.6"),
			GitHubToken:   os.Getenv("GITHUB_TOKEN"),
			ExtensionsDir: getEnvDefault("EXTENSIONS_DIR", "extensions/installed"),
		}
	})
	return cfg
}

// ResetConfigForTests — 测试时清缓存。
func ResetConfigForTests() {
	cfg = nil
	cfgOnce = sync.Once{}
}

func getEnvDefault(key, def string) string {
	v := os.Getenv(key)
	if v == "" {
		return def
	}
	return v
}
