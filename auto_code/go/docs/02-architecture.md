# 架构设计

## 分层
- **Handler 层**：`internal/handler/user_handler.go` 负责路由匹配、请求解析、调用 Service、写统一响应；`middleware.go` 提供 CORS 与日志；`response.go` 提供 `WriteJSON`/`WriteError`。
- **Service 层**：`internal/service/user_service.go` 承载业务校验与错误定义（`errors.go` 中 `ErrNotFound`、`ErrValidation`、`ErrConflict`）。
- **Repository 层**：`internal/repository/user_repository.go` 内存实现，`map[int64]*model.User` + `sync.RWMutex` + 自增 `nextID`。
- **Model 层**：`internal/model/user.go` 定义 `User` 结构体与 JSON 标签。

## 技术选型
- 语言：Go 1.22，仅标准库 `net/http`、`encoding/json`、`sync`、`regexp`、`time`。
- 路由：`http.ServeMux`，使用 Go 1.22 路径模式 `GET /api/users/{id}`。
- 前端：Vite + 原生 JS + fetch，开发端口 5173/5174。

## 部署
- 后端单进程监听 `:8072`，`main.go` 中构造 Repository → Service → Handler 并注册路由。
- 前端 `npm run dev` 启动，通过 CORS 访问后端。
- 健康检查 `GET /health` 不依赖任何业务层。

## 关键流程
1. 请求进入 CORS 中间件 → 路由分发 → Handler 解析 → Service 校验 → Repository 读写 → 统一响应。
2. 错误经 `service/errors.go` 分类映射为 HTTP 状态码（400/404/409/500）。
