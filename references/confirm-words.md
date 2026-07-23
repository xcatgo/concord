# Concord Confirmation Words

The main session interprets short replies according to the current `focus_phase`.

## Confirm

- English: `y`, `yes`, `ok`, `okay`, `go`, `continue`, `approved`
- Chinese: `好`, `可以`, `确认`, `继续`, `同意`, `通过`, `开始`

## Revise

- English: `no`, `revise`, `change`, `rework`, `fix`
- Chinese: `不`, `不对`, `修改`, `调整`, `重来`, `改一下`

## Abort

- English: `abort`, `quit`, `stop`, `cancel`
- Chinese: `不做了`, `终止`, `取消`, `算了`

## Rollback

- English: `rollback`, `revert`, `undo`, `go back`
- Chinese: `回退`, `撤销`, `回到上一阶段`, `重新规划`

Rollback has priority over ordinary revision because it changes lifecycle phase.
