package core

import "fmt"

// 错误码常量（和 Python 版本对齐，便于跨栈观察）。
const (
	ErrCodeCapabilityNotFound = "CAPABILITY_NOT_FOUND"
	ErrCodeInvalidInput       = "INVALID_INPUT"
	ErrCodeLLMError           = "LLM_ERROR"
	ErrCodeSkillInstallFailed = "SKILL_INSTALL_FAILED"
	ErrCodeMCPInstallFailed   = "MCP_INSTALL_FAILED"
	ErrCodeInternalError      = "INTERNAL_ERROR"
)

// ServiceError 是业务异常基类，handler 会转成 ErrorEnvelope。
type ServiceError struct {
	Code    string
	Message string
	Details map[string]interface{}
}

func (e *ServiceError) Error() string { return fmt.Sprintf("%s: %s", e.Code, e.Message) }

func NewServiceError(code, message string, details map[string]interface{}) *ServiceError {
	if details == nil {
		details = map[string]interface{}{}
	}
	return &ServiceError{Code: code, Message: message, Details: details}
}

func ErrCapabilityNotFound(name string) *ServiceError {
	return NewServiceError(ErrCodeCapabilityNotFound, fmt.Sprintf("capability '%s' 未注册", name), map[string]interface{}{"capability": name})
}

func ErrInvalidInput(msg string, details map[string]interface{}) *ServiceError {
	return NewServiceError(ErrCodeInvalidInput, msg, details)
}

func ErrLLM(msg string, details map[string]interface{}) *ServiceError {
	return NewServiceError(ErrCodeLLMError, msg, details)
}

func ErrSkillInstall(msg string, details map[string]interface{}) *ServiceError {
	return NewServiceError(ErrCodeSkillInstallFailed, msg, details)
}

func ErrMCPInstall(msg string, details map[string]interface{}) *ServiceError {
	return NewServiceError(ErrCodeMCPInstallFailed, msg, details)
}
