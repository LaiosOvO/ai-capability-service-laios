package api

import (
	"github.com/gin-gonic/gin"

	"ai-capability-service/internal/core"
	"ai-capability-service/internal/skill"
)

type installSkillBody struct {
	GitHubURL string `json:"github_url"`
	Prompt    string `json:"prompt"`
}

func ListSkills(c *gin.Context) {
	sw := core.NewStopwatch()
	installed := skill.GetManager().List()

	activeNames := []string{}
	for _, ci := range core.GetRegistry().List() {
		if ci.Active && len(ci.Source) > 6 && ci.Source[:6] == "skill:" {
			activeNames = append(activeNames, ci.Name)
		}
	}
	c.JSON(200, core.Success(
		map[string]interface{}{
			"installed": installed,
			"active":    activeNames,
			"count":     len(installed),
		},
		core.GenRequestID(""), "", sw.ElapsedMs(),
	))
}

func InstallSkill(c *gin.Context) {
	var body installSkillBody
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
	mgr := skill.GetManager()
	var (
		out skill.InstalledSkill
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
	c.JSON(200, core.Success(
		map[string]interface{}{
			"name":        out.Name,
			"github_url":  out.GitHubURL,
			"description": out.Description,
			"local_path":  out.LocalPath,
			"source":      out.Source,
		},
		requestID, "", sw.ElapsedMs(),
	))
}
