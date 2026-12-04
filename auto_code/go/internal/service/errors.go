package service

import "net/http"

// ApiError 统一业务错误：成功 {code:0,...}；失败 {code:<http>,message,error:<码>}
type ApiError struct {
	Status  int
	Code    string
	Message string
}

func (e *ApiError) Error() string { return e.Message }

// HTTPStatus 返回 HTTP 状态码，供 handler 层引用
func (e *ApiError) HTTPStatus() int { return e.Status }

var (
	ErrValidation = &ApiError{http.StatusBadRequest, "VALIDATION_ERROR", "请求参数非法"}
	ErrInvalidID  = &ApiError{http.StatusBadRequest, "VALIDATION_ERROR", "图书 id 必须为大于 0 的整数"}
	ErrNotFound   = &ApiError{http.StatusNotFound, "NOT_FOUND", "图书不存在"}
	ErrInternal   = &ApiError{http.StatusInternalServerError, "INTERNAL_ERROR", "服务内部错误"}

	// 用户模块错误码（与 04-api.md 汇总表一致）
	ErrUserNameEmpty     = &ApiError{http.StatusBadRequest, "1001", "姓名不能为空"}
	ErrUserNameTooLong   = &ApiError{http.StatusBadRequest, "1001", "姓名长度不能超过 50 个字符"}
	ErrUserInvalidID     = &ApiError{http.StatusBadRequest, "1001", "id 非法"}
	ErrUserAgeRange      = &ApiError{http.StatusBadRequest, "1001", "年龄范围非法（0-150）"}
	ErrUserEmailFormat   = &ApiError{http.StatusBadRequest, "1001", "邮箱格式非法"}
	ErrUserPhoneFormat   = &ApiError{http.StatusBadRequest, "1001", "手机号格式非法"}
	ErrUserStatusInvalid = &ApiError{http.StatusBadRequest, "1001", "状态非法（0-1）"}
	ErrUserEmailConflict = &ApiError{http.StatusConflict, "1003", "邮箱已存在"}
	ErrUserNotFound      = &ApiError{http.StatusNotFound, "1002", "用户不存在"}
	ErrUserInternal      = &ApiError{http.StatusInternalServerError, "1000", "内部错误"}
)

// ServiceError 是 ApiError 的别名类型，便于 handler 层使用 service.ServiceError 引用。
type ServiceError = ApiError

// 通用错误码常量，供 handler 层引用。
const (
	CodeValidation = "VALIDATION_ERROR"
	CodeNotFound   = "NOT_FOUND"
	CodeInternal   = "INTERNAL_ERROR"
)
