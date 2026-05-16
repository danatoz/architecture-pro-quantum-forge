import argparse
import logging
import os

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import Application, CommandHandler, MessageHandler, filters

from rag_bot import RAGBot, answer_with_llm
from llm_backends import create_llm

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

MAX_MSG_LEN = 4000

bot: RAGBot = None
llm = None
use_few_shot = True
use_cot = True


def split_message(text: str, max_len: int = MAX_MSG_LEN):
    lines = text.split("\n")
    chunks = []
    current = ""
    for line in lines:
        if len(current) + len(line) + 1 > max_len:
            chunks.append(current)
            current = line
        else:
            current = (current + "\n" + line).strip()
    if current:
        chunks.append(current)
    return chunks


async def start(update: Update, _context):
    await update.message.reply_text(
        "Welcome to *QuantumForge RAG Bot*!\n\n"
        "I answer questions based on the Star Wars replaced-terms knowledge base.\n\n"
        "Commands:\n"
        "/help  — show this message\n"
        "/mode  — toggle reasoning mode (CoT on/off)\n\n"
        "Just send me a question!",
        parse_mode=ParseMode.MARKDOWN,
    )


async def help_cmd(update: Update, _context):
    await start(update, _context)


async def mode(update: Update, _context):
    global use_cot
    use_cot = not use_cot
    status = "enabled" if use_cot else "disabled"
    await update.message.reply_text(
        f"Chain-of-Thought reasoning is now *{status}*.", parse_mode=ParseMode.MARKDOWN
    )


async def handle_message(update: Update, _context):
    global bot, llm, use_few_shot, use_cot

    query = update.message.text.strip()
    if not query:
        return

    await update.message.chat.send_chat_action("typing")

    try:
        result = answer_with_llm(
            bot, query, llm,
            use_few_shot=use_few_shot,
            use_cot=use_cot,
        )
        answer = result.get("answer", "No answer generated.")
        sources = ", ".join(
            dict.fromkeys(d["source"] for d in result.get("retrieved_docs", []))
        )

        full_text = answer
        if sources:
            full_text += f"\n\n📍 Sources: {sources}"

        parts = split_message(full_text)
        for part in parts:
            await update.message.reply_text(part)
    except Exception as exc:
        logger.exception("Error processing query")
        await update.message.reply_text(f"Error: {exc}")


def main():
    parser = argparse.ArgumentParser(description="QuantumForge RAG Bot (Telegram)")
    parser.add_argument("--llm", choices=["mock", "huggingface", "ollama"], default="mock")
    parser.add_argument("--model", type=str, default=None)
    parser.add_argument("--token", type=str, default=None,
                        help="Telegram bot token (or TELEGRAM_TOKEN env)")
    args = parser.parse_args()

    token = args.token or os.environ.get("TELEGRAM_TOKEN")
    if not token:
        print("ERROR: Provide TELEGRAM_TOKEN via --token or TELEGRAM_TOKEN env var")
        exit(1)

    global bot, llm
    print("Initializing RAGBot...")
    bot = RAGBot()
    llm = create_llm(args.llm, args.model)
    print("Starting Telegram bot...")

    app = (
        Application.builder()
        .token(token)
        .build()
    )
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("mode", mode))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    print("Bot is running. Press Ctrl+C to stop.")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
