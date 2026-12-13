# OBS command queue

## Goal

Define how `tradepit-api` and `tradepit-obs` exchange `obs.command` messages so
commands are applied at-least-once and removed only after successful apply.

## Flow

```text
producer (disclaimer / future features)
        |
        v
  enqueue obs.command (unique id)
        |
        v
GET /v1/obs/commands  <---  tradepit-obs poll
        |
        v
  apply via OBS WebSocket
        |
        v
POST /v1/obs/commands/ack {"ids":[...]}  ---> remove from API buffer
```

## Contracts

- Command: [`schemas/obs_command.schema.json`](../../schemas/obs_command.schema.json)
- Ack: [`schemas/obs_command_ack.schema.json`](../../schemas/obs_command_ack.schema.json)

## Semantics

- Delivery: **at-least-once** until ack
- Idempotency key: `obs.command.id`
- Ack removes matching ids from the in-memory deque
- Unknown ids in ack are ignored (response `acked` lists only removed ids)
- Crash before ack may redeliver; OBS adapter must tolerate re-apply or rely on
  OBS being effectively idempotent for the same action/target

## Non-goals

- Persistent broker (Redis/NATS)
- Exactly-once delivery
- Ordered multi-consumer fan-out

## Test plan

- Show disclaimer → GET commands → ack → GET returns fewer/empty
- Invalid ack body → `http_error` 400
