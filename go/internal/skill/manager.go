// Package skill - 动态 skill 安装器。
package skill

import (
	"encoding/json"
	"fmt"
	"net/http"
	"net/url"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"strings"
	"sync"

	"gopkg.in/yaml.v3"

	"ai-capability-service/internal/capabilities"
	"ai-capability-service/internal/core"
	"ai-capability-service/internal/llm"
)

// InstalledSkill 元信息。
type InstalledSkill struct {
	Name        string `json:"name"`
	GitHubURL   string `json:"github_url"`
	Description string `json:"description"`
	LocalPath   string `json:"local_path"`
	Source      string `json:"source"` // "direct_url" | "prompt_search"
}

// Manager 单例。
type Manager struct {
	mu        sync.RWMutex
	installed map[string]InstalledSkill
}

var (
	mgr     *Manager
	mgrOnce sync.Once
)

func GetManager() *Manager {
	mgrOnce.Do(func() {
		mgr = &Manager{installed: map[string]InstalledSkill{}}
	})
	return mgr
}

func ResetForTests() {
	mgr = nil
	mgrOnce = sync.Once{}
}

func (m *Manager) List() []InstalledSkill {
	m.mu.RLock()
	defer m.mu.RUnlock()
	out := make([]InstalledSkill, 0, len(m.installed))
	for _, s := range m.installed {
		out = append(out, s)
	}
	return out
}

func (m *Manager) InstallFromURL(githubURL string) (InstalledSkill, error) {
	return m.install(githubURL, "direct_url")
}

func (m *Manager) InstallFromPrompt(prompt string) (InstalledSkill, error) {
	if strings.TrimSpace(prompt) == "" {
		return InstalledSkill{}, core.ErrInvalidInput("prompt 为空", nil)
	}
	repoURL, err := m.searchBest(prompt)
	if err != nil {
		return InstalledSkill{}, err
	}
	return m.install(repoURL, "prompt_search")
}

// ----- 内部 -----

var githubURLRe = regexp.MustCompile(`^(?:https?://)?github\.com/([\w.\-]+)/([\w.\-]+?)(?:\.git)?/?$`)

func parseGitHubURL(u string) (owner, repo string, err error) {
	m := githubURLRe.FindStringSubmatch(strings.TrimSpace(u))
	if m == nil {
		return "", "", core.ErrInvalidInput("不是合法的 GitHub URL: "+u, nil)
	}
	return m[1], m[2], nil
}

func (m *Manager) install(githubURL, source string) (InstalledSkill, error) {
	owner, repo, err := parseGitHubURL(githubURL)
	if err != nil {
		return InstalledSkill{}, err
	}
	target := filepath.Join(core.GetConfig().ExtensionsDir, repo)
	_ = os.MkdirAll(filepath.Dir(target), 0o755)
	_ = os.RemoveAll(target)

	cmd := exec.Command("git", "clone", "--depth=1", githubURL, target)
	out, err := cmd.CombinedOutput()
	if err != nil {
		return InstalledSkill{}, core.ErrSkillInstall(
			"git clone 失败: "+githubURL,
			map[string]interface{}{"stderr": truncate(string(out), 500)},
		)
	}

	name, desc := extractMetadata(target, repo)
	skill := InstalledSkill{
		Name:        name,
		GitHubURL:   fmt.Sprintf("https://github.com/%s/%s", owner, repo),
		Description: desc,
		LocalPath:   target,
		Source:      source,
	}
	m.mu.Lock()
	m.installed[name] = skill
	m.mu.Unlock()

	// 注册成可调用 capability
	core.GetRegistry().Register(
		capabilities.PromptCapability{
			NameStr:        name,
			DescriptionStr: desc,
			System: fmt.Sprintf("你正在以「%s」技能模式工作。技能说明：%s\n"+
				"请基于用户输入产出该技能领域的高质量结果。只输出结果本身。", name, desc),
			UserTemplate:   "{input}",
			RequiredFields: []string{"input"},
		},
		"skill:"+name,
	)
	return skill, nil
}

func (m *Manager) searchBest(prompt string) (string, error) {
	// 1) LLM 生成关键词
	kw := llmKeywords(prompt)
	// 2) GitHub 搜索
	items, err := githubSearch(kw)
	if err != nil {
		return "", err
	}
	if len(items) == 0 {
		return "", core.ErrSkillInstall("GitHub 搜索无结果", map[string]interface{}{"keywords": kw})
	}
	// 3) LLM 选最佳；失败 fallback 取第一
	idx := llmPick(prompt, items)
	if idx < 0 || idx >= len(items) {
		idx = 0
	}
	if url, ok := items[idx]["html_url"].(string); ok {
		return url, nil
	}
	return "", core.ErrSkillInstall("结果缺少 html_url", nil)
}

func llmKeywords(prompt string) string {
	sys := "你帮用户在 GitHub 上找一个能完成某任务的开源仓库。" +
		"请从用户描述提炼 3-6 个英文搜索关键词，用空格连接。只输出关键词。"
	if res, err := llm.Chat(sys, prompt, 100); err == nil {
		return res
	}
	// fallback
	re := regexp.MustCompile(`[A-Za-z]+`)
	return strings.Join(re.FindAllString(prompt, -1), " ")
}

func llmPick(prompt string, items []map[string]interface{}) int {
	var b strings.Builder
	for i, c := range items {
		if i >= 10 {
			break
		}
		desc, _ := c["description"].(string)
		fullName, _ := c["full_name"].(string)
		stars := 0
		if s, ok := c["stargazers_count"].(float64); ok {
			stars = int(s)
		}
		fmt.Fprintf(&b, "%d. %s ⭐%d — %s\n", i, fullName, stars, desc)
	}
	sys := "你在挑一个最匹配用户需求的 GitHub 仓库。只输出 0 开始的编号，不要解释。"
	ans, err := llm.Chat(sys, "用户需求: "+prompt+"\n候选:\n"+b.String(), 30)
	if err != nil {
		return 0
	}
	re := regexp.MustCompile(`\d+`)
	if m := re.FindString(ans); m != "" {
		var n int
		fmt.Sscanf(m, "%d", &n)
		return n
	}
	return 0
}

func githubSearch(keywords string) ([]map[string]interface{}, error) {
	q := url.Values{}
	q.Set("q", keywords)
	q.Set("sort", "stars")
	q.Set("order", "desc")
	q.Set("per_page", "10")
	req, _ := http.NewRequest("GET", "https://api.github.com/search/repositories?"+q.Encode(), nil)
	req.Header.Set("Accept", "application/vnd.github+json")
	if tok := core.GetConfig().GitHubToken; tok != "" {
		req.Header.Set("Authorization", "Bearer "+tok)
	}
	resp, err := http.DefaultClient.Do(req)
	if err != nil {
		return nil, core.ErrSkillInstall("GitHub 搜索网络错误: "+err.Error(), nil)
	}
	defer resp.Body.Close()
	if resp.StatusCode != 200 {
		return nil, core.ErrSkillInstall(fmt.Sprintf("GitHub Search 返回 %d", resp.StatusCode), nil)
	}
	var payload struct {
		Items []map[string]interface{} `json:"items"`
	}
	if err := json.NewDecoder(resp.Body).Decode(&payload); err != nil {
		return nil, core.ErrSkillInstall("解析 GitHub 响应失败: "+err.Error(), nil)
	}
	return payload.Items, nil
}

func extractMetadata(repoDir, fallbackName string) (name, desc string) {
	yamlPath := filepath.Join(repoDir, "skill.yaml")
	if data, err := os.ReadFile(yamlPath); err == nil {
		var m struct {
			Name        string `yaml:"name"`
			Description string `yaml:"description"`
		}
		if yaml.Unmarshal(data, &m) == nil {
			if m.Name == "" {
				m.Name = fallbackName
			}
			return m.Name, m.Description
		}
	}
	for _, candidate := range []string{"README.md", "README", "Readme.md", "readme.md"} {
		p := filepath.Join(repoDir, candidate)
		if data, err := os.ReadFile(p); err == nil {
			for _, line := range strings.Split(string(data), "\n") {
				line = strings.TrimSpace(line)
				if line == "" {
					continue
				}
				line = strings.TrimLeft(line, "# ")
				if len(line) > 300 {
					line = line[:300]
				}
				return fallbackName, line
			}
		}
	}
	return fallbackName, "无描述"
}

func truncate(s string, max int) string {
	if len(s) > max {
		return s[:max]
	}
	return s
}
