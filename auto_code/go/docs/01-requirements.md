# 用户管理 CRUD 需求

## 背景
工程 `auto_code/go` 已存在 Go 标准库 net/http 三层骨架（handler/service/repository/model），并已有 user 相关文件与 `/api/users` 路由雏形。本次为增量完善：把用户实体字段补全、后端 CRUD 打通、并新增前端用户列表页（Vite + 原生/Vue 均可，端口 5173/5174）实现增删改查交互。

## 目标
- 用户实体包含 id、姓名、年龄及常用字段（邮箱、手机号、状态、创建时间、更新时间）。
- 后端提供用户完整 CRUD：列表、详情、新增、更新、删除。
- 前端提供用户列表页，支持列表展示、新增、编辑、删除，含友好错误提示。
- 保留并确保 `GET /health` 返回 `{"status":"ok"}`。

## 范围
### 后端
- `internal/model/user.go`：用户字段与校验标签定义。
- `internal/repository/user_repository.go`：内存存储（map + 自增 id + 读写锁）实现数据访问。
- `internal/service/user_service.go`：业务校验（姓名非空、年龄范围、邮箱格式、唯一性）。
- `internal/handler/user_handler.go`：HTTP 处理、参数解析、统一响应。
- `main.go`：注册 `/api/users` 系列路由与 CORS 中间件。
### 前端
- 新增前端工程目录（Vite，端口 5173/5174），页面包含用户表格、新增/编辑弹窗表单、删除确认按钮。
- 通过 fetch 调用后端 `/api/users` 接口，统一错误提示。

## 不在范围
- 图书相关接口与页面改动。
- 用户认证、授权、角色权限。
- 持久化数据库（本期使用内存存储，重启数据丢失）。

## 非功能
- 接口响应统一结构：`{code, message, data}`。
- 所有接口启用 CORS，允许 `http://localhost:5173`、`http://localhost:5174`。
- 服务监听端口 8072。
- 前端错误提示友好，表单校验前置。
- 并发安全：仓储层使用 `sync.RWMutex`。

## 假设
- 前端采用 Vite + 原生 JS（不引入额外框架依赖），目录 `auto_code/go/web`。
- 列表暂不分页与搜索，返回全量用户（数据量小）。
- 用户 id 由后端自增生成，前端不可指定。
- 邮箱唯一，手机号可选。
