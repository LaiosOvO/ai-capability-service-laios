// Package llm - GLM (智谱 Coding Plan) 调用封装；OpenAI 兼容协议。
package llm

import (
	"context"
	"fmt"
	"sync"
	"time"

	"github.com/tmc/langchaingo/llms"
	"github.com/tmc/langchaingo/llms/openai"

	"ai-capability-service/internal/core"
)

var (
	client     llms.Model
	clientOnce sync.Once
	clientErr  error
)

func getClient() (llms.Model, error) {
	clientOnce.Do(func() {
		cfg := core.GetConfig()
		if cfg.GLMAPIKey == "" {
			clientErr = core.ErrLLM("GLM_API_KEY 未配置", nil)
			return
		}
		client, clientErr = openai.New(
			openai.WithToken(cfg.GLMAPIKey),
			openai.WithBaseURL(cfg.GLMBaseURL),
			openai.WithModel(cfg.GLMModel),
		)
	})
	return client, clientErr
}

// Chat 同步调用 LLM；返回纯文本。
func Chat(system, user string, maxTokens int) (string, error) {
	m, err := getClient()
	if err != nil {
		return "", err
	}
	ctx, cancel := context.WithTimeout(context.Background(), 90*time.Second)
	defer cancel()

	msgs := []llms.MessageContent{
		llms.TextParts(llms.ChatMessageTypeSystem, system),
		llms.TextParts(llms.ChatMessageTypeHuman, user),
	}
	opts := []llms.CallOption{llms.WithTemperature(0.3)}
	if maxTokens > 0 {
		opts = append(opts, llms.WithMaxTokens(maxTokens))
	}
	resp, err := m.GenerateContent(ctx, msgs, opts...)
	if err != nil {
		return "", core.ErrLLM(fmt.Sprintf("GLM 调用失败: %v", err), nil)
	}
	if len(resp.Choices) == 0 {
		return "", core.ErrLLM("GLM 返回为空", nil)
	}
	return resp.Choices[0].Content, nil
}

// ResetForTests — 测试用。
func ResetForTests() {
	client = nil
	clientErr = nil
	clientOnce = sync.Once{}
}

// SetClientForTests — 测试时注入 fake。
func SetClientForTests(m llms.Model) {
	client = m
	clientErr = nil
	clientOnce = sync.Once{}
	clientOnce.Do(func() {}) // 标记 Once 已用过
}
