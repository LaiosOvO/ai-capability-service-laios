package api

import (
	"github.com/gin-gonic/gin"

	"ai-capability-service/internal/core"
	"ai-capability-service/internal/mcp"
)

type installMCPBody struct {
	GitHubURL string `json:"github_url"`
	Prompt    string `json:"prompt"`
}

func ListMCPServers(c *gin.Context) {
	sw := core.NewStopwatch()
	items := mcp.GetManager().List()
	active := []string{}
	for _, it := range items {
		if it.Active {
			active = append(active, it.Name)
		}
	}
	c.JSON(200, core.Success(
		map[string]interface{}{
			"installed": items,
			"active":    active,
			"count":     len(items),
		},
		core.GenRequestID(""), "", sw.ElapsedMs(),
	))
}

func InstallMCP(c *gin.Context) {
	var body installMCPBody
	if err := c.ShouldBindJSON(&body); err != nil {
		c.JSON(400, core.Fail(core.ErrCodeInvalidInput, err.Error(),
			core.GenRequestID(""), "", 0, nil))
		return
	}
	requestID := core.GenRequestID("")
	sw := core.NewStopwatch()
	if (body.GitHubURL == "") == (body.Prompt == "") {
		c.JSON(400, core.Fail(core.ErrCodeInvalidInput,
			"github_url 和 prompt 必须二选一", requestID, "", sw.ElapsedMs(), nil))
		return
	}
	mgr := mcp.GetManager()
	var (
		out mcp.InstalledMCP
		err error
	)
	if body.GitHubURL != "" {
		out, err = mgr.InstallFromURL(body.GitHubURL)
	} else {
		out, err = mgr.InstallFromPrompt(body.Prompt)
	}
	if err != nil {
		writeServiceError(c, err, requestID, "", sw.ElapsedMs())
		return
	}
	c.JSON(200, core.Success(toMap(out), requestID, "", sw.ElapsedMs()))
}

func ActivateMCP(c *gin.Context) {
	name := c.Param("name")
	requestID := core.GenRequestID("")
	sw := core.NewStopwatch()
	out, err := mcp.GetManager().Activate(name)
	if err != nil {
		writeServiceError(c, err, requestID, "", sw.ElapsedMs())
		return
	}
	c.JSON(200, core.Success(toMap(out), requestID, "", sw.ElapsedMs()))
}

func toMap(m mcp.InstalledMCP) map[string]interface{} {
	return map[string]interface{}{
		"name":        m.Name,
		"github_url":  m.GitHubURL,
		"description": m.Description,
		"command":     m.Command,
		"source":      m.Source,
		"active":      m.Active,
	}
}
