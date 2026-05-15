package api

import (
	"errors"

	"github.com/gin-gonic/gin"

	"ai-capability-service/internal/core"
)

type runBody struct {
	Capability string                 `json:"capability" binding:"required"`
	Input      map[string]interface{} `json:"input"`
	RequestID  string                 `json:"request_id"`
}

func RunCapability(c *gin.Context) {
	var body runBody
	if err := c.ShouldBindJSON(&body); err != nil {
		c.JSON(400, core.Fail(core.ErrCodeInvalidInput, err.Error(),
			core.GenRequestID(""), "", 0, nil))
		return
	}
	requestID := core.GenRequestID(body.RequestID)
	sw := core.NewStopwatch()

	cap, err := core.GetRegistry().Get(body.Capability)
	if err != nil {
		writeServiceError(c, err, requestID, body.Capability, sw.ElapsedMs())
		return
	}
	data, err := cap.Run(body.Input)
	if err != nil {
		writeServiceError(c, err, requestID, body.Capability, sw.ElapsedMs())
		return
	}
	c.JSON(200, core.Success(data, requestID, body.Capability, sw.ElapsedMs()))
}

func ListCapabilities(c *gin.Context) {
	sw := core.NewStopwatch()
	c.JSON(200, core.Success(
		map[string]interface{}{"capabilities": core.GetRegistry().List()},
		core.GenRequestID(""), "", sw.ElapsedMs(),
	))
}

func writeServiceError(c *gin.Context, err error, requestID, capability string, elapsedMs int64) {
	var svc *core.ServiceError
	if errors.As(err, &svc) {
		c.JSON(200, core.Fail(svc.Code, svc.Message, requestID, capability, elapsedMs, svc.Details))
		return
	}
	c.JSON(500, core.Fail(core.ErrCodeInternalError, err.Error(), requestID, capability, elapsedMs, nil))
}
