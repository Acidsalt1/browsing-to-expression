# Backend

真人-Agent 混合社交讨论实验平台的后端服务。

## 职责

- 用户认证与权限管理（参与者、研究者、管理员）
- 讨论区 CRUD：话题创建、消息收发、线程管理
- Agent 调度：将 Agent 回复注入讨论流，控制时序与频率
- 实验逻辑：分组随机化、条件控制、阶段切换
- 数据采集：行为日志、消息记录、时间戳写入
- API 网关：为前端和 Agent 模块提供统一接口

## 技术选型（待定）

- 语言：Python (FastAPI) / Node.js (NestJS) / Go
- 实时：WebSocket / Socket.IO
- 任务队列：Celery / BullMQ
