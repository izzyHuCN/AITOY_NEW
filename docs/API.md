# 独立网关接口

当前实现只监听本机，不是生产上线接口，不接旧服务器。

`POST /v1/turn` 的JSON字段固定为request_id、role、locale、text；设备ID由鉴权头X-Device-ID取得。X-Timestamp允许60秒偏差，X-Signature为每设备密钥的HMAC-SHA256，签名绑定方法、路径、设备ID、时间戳和body的SHA-256。请求体最多4096字节，text最多256字节。

成功或可解释的拒绝均返回ok、reason和text。reason可能是cloud_answer、busy、device_scope、total_budget、release_limit、daily_limit、already_started、already_unknown、already_settled、idempotency_conflict、deadline、provider_failed或ledger_unavailable。鉴权错误为401，非法输入400，过大413，内部不可用503。错误响应不返回凭据或请求正文。

所有付费提供方操作必须发生在原子接纳之后。GET /healthz只用于运维，不为每次提问先做一个健康探测。

未来音频接口需要独立协议版本：必须包含codec、采样率、声道、最大时长、录音字节上限、取消代次和幂等ID。服务端先接纳，再收费ASR；仅上传有界音频。此音频接口尚未实现，不能用当前文字模拟接口证明真实语音闭环。

客户端权益状态暂为显式端口输入，默认全部关闭。设备正式接入前需完成服务端签名权益、有效期、时钟/NVS防回滚及硬件身份适配；不信任客户端传来的“余额足够”或“已验证”标志。即使提示被篡改，服务端仍按自己的持久账本和设备范围拒绝超额。
