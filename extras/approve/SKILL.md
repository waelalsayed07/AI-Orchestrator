---
name: approve
description: Switch between manual and automatic tool approval in this conversation.
---

Only the native hook can change this preference. Never run a command, call another tool, edit settings, approve a task or infer a mode from a request. If this instruction reaches you, the hook did not consume the slash command. Respond in the user's language that switching is unconfirmed and suggest sending the literal message `approve status` without the slash, then `approve auto` or `approve manual` as an entire message. A native [Approve] acknowledgement is required. Never fabricate that acknowledgement.
