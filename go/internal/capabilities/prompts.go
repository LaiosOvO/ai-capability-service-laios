// Package capabilities - prompt 驱动的统一 capability。
//
// 设计同 Python 版：一个 capability = (name, description, system, user_template, required_fields, max_tokens_field)
// 新增能力 = 加一条 BuiltinPrompts 配置即可，不用单独写函数。
package capabilities

import (
	"fmt"
	"regexp"
	"strconv"
	"strings"

	"ai-capability-service/internal/core"
	"ai-capability-service/internal/llm"
)

// PromptCapability 把"传不同 prompt 得到不同能力"实现成结构体。
type PromptCapability struct {
	NameStr        string
	DescriptionStr string
	System         string
	UserTemplate   string
	RequiredFields []string
	MaxTokensField string // 若指定，从 input 取该字段 ×2 作为 max_tokens
}

func (p PromptCapability) Name() string        { return p.NameStr }
func (p PromptCapability) Description() string { return p.DescriptionStr }

func (p PromptCapability) Run(payload map[string]interface{}) (map[string]interface{}, error) {
	for _, f := range p.RequiredFields {
		v, ok := payload[f]
		if !ok || v == nil {
			return nil, core.ErrInvalidInput(fmt.Sprintf("%s 必填", f), map[string]interface{}{"field": f})
		}
		if s, ok := v.(string); ok && strings.TrimSpace(s) == "" {
			return nil, core.ErrInvalidInput(fmt.Sprintf("%s 必填", f), map[string]interface{}{"field": f})
		}
	}

	// 填模板：缺省字段用空字符串
	user := p.UserTemplate
	for _, field := range templateFields(p.UserTemplate) {
		val := ""
		if raw, ok := payload[field]; ok && raw != nil {
			val = fmt.Sprintf("%v", raw)
		}
		user = strings.ReplaceAll(user, "{"+field+"}", val)
	}

	maxTokens := 0
	if p.MaxTokensField != "" {
		if raw, ok := payload[p.MaxTokensField]; ok {
			switch v := raw.(type) {
			case float64:
				maxTokens = int(v) * 2
			case int:
				maxTokens = v * 2
			case string:
				if n, err := strconv.Atoi(v); err == nil {
					maxTokens = n * 2
				}
			}
		}
		if maxTokens <= 0 {
			maxTokens = 512
		}
	}

	result, err := llm.Chat(p.System, user, maxTokens)
	if err != nil {
		return nil, err
	}
	return map[string]interface{}{"result": result}, nil
}

var tmplRe = regexp.MustCompile(`\{(\w+)\}`)

func templateFields(tpl string) []string {
	out := []string{}
	for _, m := range tmplRe.FindAllStringSubmatch(tpl, -1) {
		out = append(out, m[1])
	}
	return out
}

// BuiltinPrompts — 内置能力配置；加能力 = 加一条。
var BuiltinPrompts = []PromptCapability{
	{
		NameStr:        "text_summary",
		DescriptionStr: "长文本摘要",
		System: "你是专业的文本摘要助手。请用简洁、准确、客观的中文为用户输入的文本生成摘要，" +
			"保留关键信息和数字。",
		UserTemplate:   "请将以下文本压缩为不超过 {max_length} 字的摘要：\n\n{text}",
		RequiredFields: []string{"text"},
		MaxTokensField: "max_length",
	},
	{
		NameStr:        "translate",
		DescriptionStr: "文本翻译",
		System:         "你是专业翻译。把用户文本翻译为目标语言，只输出译文，不要解释、不要原文。",
		UserTemplate:   "目标语言: {target_lang}\n\n原文:\n{text}",
		RequiredFields: []string{"text"},
	},
}
