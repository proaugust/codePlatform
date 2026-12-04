# 接口清单

统一响应结构：`{"code":0,"message":"ok","data":...}`；错误时 `code` 非 0，`message` 为中文提示。

## 健康检查
### GET /health
- 响应 200：`{"status":"ok"}`

## 用户接口

### GET /api/users
- 说明：获取用户列表（全量，不分页）
- 响应 200：`data` 为 User 数组

### GET /api/users/{id}
- 说明：获取用户详情
- 路径参数：`id` int64
- 响应 200：`data` 为 User 对象
- 错误：400 id 非法；404 用户不存在

### POST /api/users
- 说明：新增用户
- 请求体字段：`name`、`age`、`email`、`phone`、`status`
- 响应 201：`data` 为新建 User（含 id、created_at、updated_at）
- 错误：400 校验失败；409 邮箱已存在

### PUT /api/users/{id}
- 说明：全量更新用户
- 路径参数：`id` int64
- 请求体字段：`name`、`age`、`email`、`phone`、`status`
- 响应 200：`data` 为更新后 User
- 错误：400 校验失败；404 用户不存在；409 邮箱冲突

### DELETE /api/users/{id}
- 说明：删除用户
- 路径参数：`id` int64
- 响应 200：`data` 为 `null`
- 错误：400 id 非法；404 用户不存在

## 错误码约定
| HTTP | code | 含义 |
| --- | --- | --- |
| 400 | 1001 | 参数解析或校验失败 |
| 404 | 1002 | 资源不存在 |
| 409 | 1003 | 唯一性冲突 |
| 500 | 1000 | 服务内部错误 |

## CORS
- 允许来源：`http://localhost:5173`、`http://localhost:5174`
- 允许方法：GET、POST、PUT、DELETE、OPTIONS
- 允许头：Content-Type
- 预检 OPTIONS 返回 204
