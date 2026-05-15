package api

import (
	"github.com/gin-gonic/gin"

	"ai-capability-service/internal/capabilities"
	"ai-capability-service/internal/core"
)

// SetupRouter 把全部路由 + 内置 capability 注册起来。
func SetupRouter() *gin.Engine {
	r := gin.New()
	r.Use(gin.Recovery(), accessLog())

	// 注册内置 capability（一行配置 = 一个能力）
	for _, p := range capabilities.BuiltinPrompts {
		core.GetRegistry().Register(p, "builtin")
	}

	r.GET("/health", func(c *gin.Context) {
		c.JSON(200, gin.H{"ok": true, "service": "go"})
	})

	v1 := r.Group("/v1")
	{
		caps := v1.Group("/capabilities")
		caps.POST("/run", RunCapability)
		caps.GET("", ListCapabilities)

		sk := v1.Group("/skills")
		sk.GET("", ListSkills)
		sk.POST("/install", InstallSkill)

		mc := v1.Group("/mcp")
		mc.GET("/servers", ListMCPServers)
		mc.POST("/install", InstallMCP)
		mc.POST("/:name/activate", ActivateMCP)
	}
	return r
}
