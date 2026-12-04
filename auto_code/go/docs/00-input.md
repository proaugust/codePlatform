# 需求结论（澄清确认）

## 摘要
需求两轮一致，均为用户列表 CRUD 且前后端都要；工程已有 user 后端骨架，属意图清楚的增量改动，可执行。

## 目标
- 用户实体含 id、姓名、年龄等常用字段
- 后端提供用户完整 CRUD 接口
- 前端提供用户列表与增删改查操作
- 保留 GET /health

## 范围
- internal/model/user.go 字段定义
- internal/repository/user_repository.go 数据访问
- internal/service/user_service.go 业务逻辑
- internal/handler/user_handler.go 接口处理
- main.go 注册 /api/users 路由
- 前端用户列表页与 CRUD 交互
- GET /health 健康检查

## 不在范围
- 图书相关接口与页面改动
- 用户认证与权限

## 非功能
- 接口返回结构统一
- 前端错误提示友好

## 待决问题（确认时已接受）
- 用户字段除 id/姓名/年龄外是否还需邮箱、创建时间等
- 前端技术栈与放置目录（上次前端生成失败）
- 列表是否需要分页与搜索

## 用户硬需求（最高优先级，必须体现在 docs/计划/代码中）
- 创建一个用户列表，包括id名字年龄等等常用自动，维护crud
- 创建一个用户列表，包括id名字年龄等等常用自动，维护crud,前后端都加上

## 硬约束
- 必须提供 GET /health
- 若工程已存在：默认增量修改，禁止无故改成无关新业务系统
- 用户硬需求中的接口（如 DELETE 图书）必须出现在 API 文档与实现中
