// Package mcp - MCP server 管理器（注册 + 列出）。
package mcp

import (
	"encoding/json"
	"fmt"
	"net/http"
	"net/url"
	"regexp"
	"strings"
	"sync"

	"ai-capability-service/internal/core"
	"ai-capability-service/internal/llm"
)

type InstalledMCP struct {
	Name        string `json:"name"`
	GitHubURL   string `json:"github_url"`
	Description string `json:"description"`
	Command     string `json:"command"`
	Source      string `json:"source"`
	Active      bool   `json:"active"`
}

type Manager struct {
	mu        sync.RWMutex
	installed map[string]InstalledMCP
}

var (
	mgr     *Manager
	mgrOnce sync.Once
)

func GetManager() *Manager {
	mgrOnce.Do(func() {
		mgr = &Manager{installed: map[string]InstalledMCP{}}
	})
	return mgr
}

func ResetForTests() {
	mgr = nil
	mgrOnce = sync.Once{}
}

func (m *Manager) List() []InstalledMCP {
	m.mu.RLock()
	defer m.mu.RUnlock()
	out := make([]InstalledMCP, 0, len(m.installed))
	for _, v := range m.installed {
		out = append(out, v)
	}
	return out
}

func (m *Manager) InstallFromURL(u string) (InstalledMCP, error) {
	return m.register(u, "direct_url")
}

func (m *Manager) InstallFromPrompt(prompt string) (InstalledMCP, error) {
	if strings.TrimSpace(prompt) == "" {
		return InstalledMCP{}, core.ErrInvalidInput("prompt 为空", nil)
	}
	repoURL, err := m.searchBest(prompt)
	if err != nil {
		return InstalledMCP{}, err
	}
	return m.register(repoURL, "prompt_search")
}

func (m *Manager) Activate(name string) (InstalledMCP, error) {
	m.mu.Lock()
	defer m.mu.Unlock()
	v, ok := m.installed[name]
	if !ok {
		return InstalledMCP{}, core.ErrInvalidInput(fmt.Sprintf("MCP '%s' 未安装", name), nil)
	}
	v.Active = true
	m.installed[name] = v
	return v, nil
}

// ---------- 内部 ----------

var ghRe = regexp.MustCompile(`^(?:https?://)?github\.com/([\w.\-]+)/([\w.\-]+?)(?:\.git)?/?$`)

func (m *Manager) register(githubURL, source string) (InstalledMCP, error) {
	mm := ghRe.FindStringSubmatch(strings.TrimSpace(githubURL))
	if mm == nil {
		return InstalledMCP{}, core.ErrInvalidInput("不是合法的 GitHub URL: "+githubURL, nil)
	}
	owner, repo := mm[1], mm[2]
	desc := fetchRepoDesc(owner, repo)
	rec := InstalledMCP{
		Name:        repo,
		GitHubURL:   fmt.Sprintf("https://github.com/%s/%s", owner, repo),
		Description: desc,
		Command:     "npx -y " + repo,
		Source:      source,
	}
	m.mu.Lock()
	m.installed[repo] = rec
	m.mu.Unlock()
	return rec, nil
}

func (m *Manager) searchBest(prompt string) (string, error) {
	sys := "你帮用户在 GitHub 上找一个 MCP server 仓库。" +
		"请生成 3-5 个英文搜索词（必须包含 mcp）。只输出关键词。"
	kw, err := llm.Chat(sys, prompt, 100)
	if err != nil || kw == "" {
		kw = "mcp " + prompt
	}
	if !strings.Contains(strings.ToLower(kw), "mcp") {
		kw = "mcp " + kw
	}
	items, err := githubSearch(kw)
	if err != nil {
		return "", err
	}
	if len(items) == 0 {
		return "", core.ErrMCPInstall("没找到 MCP server 仓库", map[string]interface{}{"keywords": kw})
	}
	if url, ok := items[0]["html_url"].(string); ok {
		return url, nil
	}
	return "", core.ErrMCPInstall("结果缺少 html_url", nil)
}

func fetchRepoDesc(owner, repo string) string {
	req, _ := http.NewRequest("GET", fmt.Sprintf("https://api.github.com/repos/%s/%s", owner, repo), nil)
	req.Header.Set("Accept", "application/vnd.github+json")
	if tok := core.GetConfig().GitHubToken; tok != "" {
		req.Header.Set("Authorization", "Bearer "+tok)
	}
	resp, err := http.DefaultClient.Do(req)
	if err != nil || resp.StatusCode != 200 {
		return ""
	}
	defer resp.Body.Close()
	var payload struct {
		Description string `json:"description"`
	}
	if json.NewDecoder(resp.Body).Decode(&payload) == nil {
		return payload.Description
	}
	return ""
}

func githubSearch(keywords string) ([]map[string]interface{}, error) {
	q := url.Values{}
	q.Set("q", keywords)
	q.Set("sort", "stars")
	q.Set("order", "desc")
	q.Set("per_page", "5")
	req, _ := http.NewRequest("GET", "https://api.github.com/search/repositories?"+q.Encode(), nil)
	req.Header.Set("Accept", "application/vnd.github+json")
	if tok := core.GetConfig().GitHubToken; tok != "" {
		req.Header.Set("Authorization", "Bearer "+tok)
	}
	resp, err := http.DefaultClient.Do(req)
	if err != nil {
		return nil, core.ErrMCPInstall("GitHub 搜索网络错误: "+err.Error(), nil)
	}
	defer resp.Body.Close()
	if resp.StatusCode != 200 {
		return nil, core.ErrMCPInstall(fmt.Sprintf("GitHub Search %d", resp.StatusCode), nil)
	}
	var payload struct {
		Items []map[string]interface{} `json:"items"`
	}
	if err := json.NewDecoder(resp.Body).Decode(&payload); err != nil {
		return nil, core.ErrMCPInstall("解析 GitHub 响应失败: "+err.Error(), nil)
	}
	return payload.Items, nil
}
