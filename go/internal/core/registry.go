package core

import (
	"sync"
)

// Capability 接口 — 与 Python 版的 protocol 等价。
type Capability interface {
	Name() string
	Description() string
	Run(payload map[string]interface{}) (map[string]interface{}, error)
}

// CapabilityRegistry 内存注册表，线程安全。
type CapabilityRegistry struct {
	mu     sync.RWMutex
	items  map[string]registryEntry
	active map[string]bool // 最近调用过
}

type registryEntry struct {
	cap    Capability
	source string
}

var (
	reg     *CapabilityRegistry
	regOnce sync.Once
)

func GetRegistry() *CapabilityRegistry {
	regOnce.Do(func() {
		reg = &CapabilityRegistry{
			items:  map[string]registryEntry{},
			active: map[string]bool{},
		}
	})
	return reg
}

func ResetRegistryForTests() {
	reg = nil
	regOnce = sync.Once{}
}

func (r *CapabilityRegistry) Register(c Capability, source string) {
	r.mu.Lock()
	defer r.mu.Unlock()
	r.items[c.Name()] = registryEntry{cap: c, source: source}
}

func (r *CapabilityRegistry) Get(name string) (Capability, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	entry, ok := r.items[name]
	if !ok {
		return nil, ErrCapabilityNotFound(name)
	}
	r.active[name] = true
	return entry.cap, nil
}

// CapabilityInfo 列表展示项。
type CapabilityInfo struct {
	Name        string `json:"name"`
	Description string `json:"description"`
	Source      string `json:"source"`
	Active      bool   `json:"active"`
}

func (r *CapabilityRegistry) List() []CapabilityInfo {
	r.mu.RLock()
	defer r.mu.RUnlock()
	out := make([]CapabilityInfo, 0, len(r.items))
	for _, e := range r.items {
		out = append(out, CapabilityInfo{
			Name: e.cap.Name(), Description: e.cap.Description(),
			Source: e.source, Active: r.active[e.cap.Name()],
		})
	}
	return out
}
