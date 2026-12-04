# 架构

## 分层
- `main.go`：装配路由、中间件、静态资源、启动 HTTP 服务（:8072）。
- `internal/handler`：HTTP 入口，参数解析、校验转发、统一响应封装（`response.go`）、中间件（CORS、日志、panic 恢复，`middleware.go`）。
- `internal/service`：业务规则与输入校验，错误语义（`errors.go`）。
- `internal/repository`：内存数据访问，读写锁保护，接口化以便替换。
- `internal/model`：领域模型与 DTO。

## 技术选型
- 语言/运行时：Go 1.22。
- Web：标准库 `net/http`，使用 `http.ServeMux` 的路径模式（`GET /api/users/{id}` 等）。
- 序列化：`encoding/json`。
- 存储：进程内内存 map + `sync.RWMutex`。
- 前端：静态 HTML + 原生 JS + fetch，置于 `web/` 目录，由后端 `http.FileServer` 托管。

## 模块
- 用户模块：model.User、repository.UserRepository、service.UserService、handler.UserHandler。
- 健康检查：`GET /health`。
- 通用：统一响应结构 `{code,message,data}`；错误码常量。

## 部署
- 单二进制部署，监听 8072。
- 静态前端与 API 同源，避免额外跨域；同时开启 CORS 以支持 Vite 5173/5174 本地开发。
- 健康检查用于探活。
