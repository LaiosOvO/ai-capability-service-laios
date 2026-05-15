package tests

import (
	"strings"
	"testing"

	"ai-capability-service/internal/core"
)

func TestSuccessEnvelope(t *testing.T) {
	env := core.Success(map[string]interface{}{"result": "hi"}, "r1", "text_summary", 12)
	if !env.OK {
		t.Fatalf("ok should be true")
	}
	if env.Data["result"] != "hi" {
		t.Fatalf("data.result mismatch")
	}
	if env.Meta.RequestID != "r1" || env.Meta.Capability != "text_summary" || env.Meta.ElapsedMs != 12 {
		t.Fatalf("meta mismatch: %+v", env.Meta)
	}
}

func TestFailEnvelope(t *testing.T) {
	env := core.Fail(core.ErrCodeInvalidInput, "x 必填", "r1", "translate", 5, map[string]interface{}{"field": "x"})
	if env.OK {
		t.Fatalf("ok should be false")
	}
	if env.Error.Code != core.ErrCodeInvalidInput {
		t.Fatalf("code mismatch: %s", env.Error.Code)
	}
	if env.Error.Details["field"] != "x" {
		t.Fatalf("details mismatch: %+v", env.Error.Details)
	}
}

func TestGenRequestID(t *testing.T) {
	if id := core.GenRequestID(""); !strings.HasPrefix(id, "req_") {
		t.Fatalf("expected req_ prefix, got %s", id)
	}
	if id := core.GenRequestID("custom"); id != "custom" {
		t.Fatalf("expected custom, got %s", id)
	}
}
