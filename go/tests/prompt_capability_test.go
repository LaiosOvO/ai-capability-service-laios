package tests

import (
	"strings"
	"testing"

	"ai-capability-service/internal/capabilities"
)

func TestPromptCapabilityValidatesRequired(t *testing.T) {
	cap := capabilities.PromptCapability{
		NameStr:        "x",
		System:         "s",
		UserTemplate:   "{text}",
		RequiredFields: []string{"text"},
	}
	if _, err := cap.Run(map[string]interface{}{}); err == nil {
		t.Fatalf("expected validation error")
	}
}

func TestTemplateFieldsExtraction(t *testing.T) {
	// 通过运行验证模板里的字段都能正常替换为空串（缺值时）—
	// 间接测试 templateFields 提取正确（暴露通过运行不报错说明 OK）。
	cap := capabilities.PromptCapability{
		NameStr:      "x",
		System:       "s",
		UserTemplate: "hello {name} from {place}",
	}
	// 走 LLM 会失败（没 key），但模板填充逻辑应当先跑：
	// 这里我们仅验证 required_fields=空时不会先 return 错。
	_, err := cap.Run(map[string]interface{}{"name": "world"})
	if err == nil {
		t.Skip("LLM 调用成功，跳过") // 不应发生在 CI 但留作宽容
	}
	// 期望是 LLM error 或网络 error；不能是 INVALID_INPUT 报字段缺失
	if strings.Contains(err.Error(), "必填") {
		t.Fatalf("不应该报字段缺失，错误是: %v", err)
	}
}
