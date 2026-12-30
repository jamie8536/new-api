# 在 Apple 芯片 Mac 上本地运行 New API

在仓库根目录执行以下命令。首次启动会从 GitHub 下载约 162 MiB 的
[New API v1.0.0-rc.53 发布包](https://github.com/QuantumNous/new-api/releases/tag/v1.0.0-rc.53)，
校验 SHA-256 后运行。使用内置 Web 控制台和 SQLite，无需 Docker、Go、Bun 或外部数据库。

```sh
sh bin/local-macos.sh start
sh bin/local-macos.sh status
```

1. 打开 [本地控制台](http://127.0.0.1:3000)。新数据库会显示初始化向导，按提示创建管理员。已有实例直接登录。
2. 个人试用时建议关闭注册。在渠道管理中添加有权使用的上游服务，选择模型和分组并测试连接。
3. 检查模型定价、用户额度与分组权限。在令牌管理中创建访问令牌。OpenAI 兼容客户端的 Base URL 填 `http://127.0.0.1:3000/v1`，使用 New API 签发的令牌。

## 启停与检查

```sh
# 检查服务状态接口
curl -fsS --noproxy '*' http://127.0.0.1:3000/api/status

# 向本仓库运行的实例发送退出信号
sh bin/local-macos.sh stop

# 等服务退出后也可以前台运行，用 Ctrl+C 停止
sh bin/local-macos.sh run
```

服务只监听 `127.0.0.1:3000`，不会配置开机启动。若端口被其他程序占用，脚本会退出。
后台启动异常时查看 `.new-api-local/logs/console.log`。

## 数据与版本

- 运行文件、临时目录、日志、缓存、数据库和密钥均位于本仓库的 `.new-api-local/`，已排除在 Git 和 Docker 构建上下文之外。请勿上传此目录。
- 备份前先停止实例并等待退出。将 `new-api.db`、同名的 `-wal` 和 `-shm` 文件（若存在）与 `.env` 一起妥善备份。丢失密钥可能导致已保存的渠道凭据无法解密。
- 脚本运行固定版本的官方程序，本地 Go 或前端源码改动不会反映在该实例中。源码开发请使用项目已有的构建流程，并另用数据库，避免跨版本迁移影响数据。
