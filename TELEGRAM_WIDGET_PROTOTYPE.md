# Telegram HTML Widget prototype (isolated)

This branch contains an isolated static visual prototype for the PM NBA detail card.

## Safety boundary
- Separate branch: `prototype/telegram-html-widget`.
- Nothing here is deployed to the production Railway service.
- `bot.py` is not changed; the production polling process is untouched.
- Default odds are clearly marked as demo data, not PM live prices.
- The prototype sends a Widget using Telegram's official `sendWidget` Bot API method.

## Visual elements
- Two-column away/home panels, large odds and probability.
- Independent 24h volume and liquidity rows.
- Best bid/ask and spread.
- Theme-aware colors, rounded panels and responsive sizing.
- Button opens the PM market.
- Refresh is deliberately not connected in this first visual pass.

## Send a demo
From a safe test environment with a test bot token and its numeric private-chat ID:

```bash
TELEGRAM_BOT_TOKEN=... python telegram_widget_prototype.py <chat_id>
```

The script validates Telegram's 32 KB HTML / 4 KB compressed limits before sending. In production, Widgets currently work in private chats with the bot.

## Official docs
https://core.telegram.org/bots/widgets
https://core.telegram.org/bots/api#sendwidget
