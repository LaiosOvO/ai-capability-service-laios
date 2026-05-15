// Package core - 统一响应封装。
package core

import (
	"time"

	"github.com/google/uuid"
)

// Meta 是所有响应都会带的元信息。
type Meta struct {
	RequestID  string `json:"request_id"`
	Capability string `json:"capability,omitempty"`
	ElapsedMs  int64  `json:"elapsed_ms"`
}

// ErrorBody 是 error envelope 里的具体错误字段。
type ErrorBody struct {
	Code    string                 `json:"code"`
	Message string                 `json:"message"`
	Details map[string]interface{} `json:"details"`
}

// SuccessEnvelope/ErrorEnvelope 对应 PRD 的两种响应格式。
type SuccessEnvelope struct {
	OK   bool                   `json:"ok"`
	Data map[string]interface{} `json:"data"`
	Meta Meta                   `json:"meta"`
}

type ErrorEnvelope struct {
	OK    bool      `json:"ok"`
	Error ErrorBody `json:"error"`
	Meta  Meta      `json:"meta"`
}

// Stopwatch 简单耗时跟踪。
type Stopwatch struct {
	start time.Time
}

func NewStopwatch() *Stopwatch                 { return &Stopwatch{start: time.Now()} }
func (s *Stopwatch) ElapsedMs() int64          { return time.Since(s.start).Milliseconds() }

// GenRequestID — 没传就生成。
func GenRequestID(provided string) string {
	if provided != "" {
		return provided
	}
	return "req_" + uuid.NewString()[:12]
}

func Success(data map[string]interface{}, requestID, capability string, elapsedMs int64) SuccessEnvelope {
	return SuccessEnvelope{
		OK:   true,
		Data: data,
		Meta: Meta{RequestID: requestID, Capability: capability, ElapsedMs: elapsedMs},
	}
}

func Fail(code, message, requestID, capability string, elapsedMs int64, details map[string]interface{}) ErrorEnvelope {
	if details == nil {
		details = map[string]interface{}{}
	}
	return ErrorEnvelope{
		OK:    false,
		Error: ErrorBody{Code: code, Message: message, Details: details},
		Meta:  Meta{RequestID: requestID, Capability: capability, ElapsedMs: elapsedMs},
	}
}
