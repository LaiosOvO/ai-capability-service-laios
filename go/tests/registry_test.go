package tests

import (
	"testing"

	"ai-capability-service/internal/capabilities"
	"ai-capability-service/internal/core"
)

type fakeCap struct{}

func (fakeCap) Name() string        { return "fake" }
func (fakeCap) Description() string { return "fake desc" }
func (fakeCap) Run(p map[string]interface{}) (map[string]interface{}, error) {
	return map[string]interface{}{"echo": p["input"]}, nil
}

func TestRegistryRegisterGetList(t *testing.T) {
	core.ResetRegistryForTests()
	reg := core.GetRegistry()
	reg.Register(fakeCap{}, "builtin")

	c, err := reg.Get("fake")
	if err != nil {
		t.Fatalf("get failed: %v", err)
	}
	if c.Name() != "fake" {
		t.Fatalf("name mismatch")
	}

	listing := reg.List()
	if len(listing) != 1 {
		t.Fatalf("expected 1 entry, got %d", len(listing))
	}
	if !listing[0].Active {
		t.Fatalf("should be active after Get")
	}
}

func TestRegistryNotFound(t *testing.T) {
	core.ResetRegistryForTests()
	reg := core.GetRegistry()
	if _, err := reg.Get("ghost"); err == nil {
		t.Fatalf("expected error")
	}
}

func TestBuiltinPromptsRegistered(t *testing.T) {
	core.ResetRegistryForTests()
	reg := core.GetRegistry()
	for _, p := range capabilities.BuiltinPrompts {
		reg.Register(p, "builtin")
	}
	if _, err := reg.Get("text_summary"); err != nil {
		t.Fatalf("text_summary should exist")
	}
	if _, err := reg.Get("translate"); err != nil {
		t.Fatalf("translate should exist")
	}
}
