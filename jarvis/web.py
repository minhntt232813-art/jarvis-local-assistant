"""JARVIS Web Chat Interface using Gradio."""
import time
import threading
from pathlib import Path
from typing import List, Optional

try:
    import gradio as gr
except ImportError:
    raise ImportError(
        "Gradio is required for the web UI. Install it with:\n"
        "  pip install gradio"
    )

from jarvis.models.local_model import LocalModel
from jarvis.core.config import config

# ── Globals (loaded once) ──────────────────────────────────────────
_model: Optional[LocalModel] = None
_model_lock = threading.Lock()

SYSTEM_PROMPT = (
    "You are JARVIS, a highly intelligent, secure, and privacy-focused AI assistant. "
    "You run entirely on the user's local machine. "
    "Be concise, helpful, and friendly. Use markdown formatting when appropriate. "
    "If the user speaks Vietnamese, reply in Vietnamese."
)


def _content_to_text(content) -> str:
    """Gradio 6 Chatbot stores message content as a list of parts
    (e.g. [{"type": "text", "text": "..."}]); older versions use a plain str."""
    if isinstance(content, str):
        return content
    if isinstance(content, dict):
        return str(content.get("text", ""))
    if isinstance(content, (list, tuple)):
        return "".join(_content_to_text(part) for part in content)
    return "" if content is None else str(content)


def _get_model() -> LocalModel:
    """Lazy-load the local model (singleton)."""
    global _model
    if _model is None:
        with _model_lock:
            if _model is None:
                _model = LocalModel()
    return _model


def stream_respond(user_message: str, history: List[dict]):
    """Stream a JARVIS response token-by-token for a real-time feel."""
    if not user_message.strip():
        yield ""
        return

    model = _get_model()

    # Build message list
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    recent = history[-20:] if len(history) > 20 else history
    for msg in recent:
        messages.append({"role": msg["role"], "content": _content_to_text(msg["content"])})
    messages.append({"role": "user", "content": user_message})

    yield from model.stream_chat(messages, max_tokens=1024, temperature=0.6)


# ── Gradio UI ──────────────────────────────────────────────────────

JARVIS_CSS = """
.gradio-container {
    max-width: 900px !important;
    margin: auto !important;
}
#jarvis-header {
    text-align: center;
    padding: 20px 0 10px 0;
}
#jarvis-footer {
    text-align: center;
    opacity: 0.5;
    font-size: 0.8em;
    padding: 8px 0;
}
"""

JARVIS_THEME = gr.themes.Soft(
    primary_hue=gr.themes.colors.blue,
    secondary_hue=gr.themes.colors.slate,
    neutral_hue=gr.themes.colors.slate,
    font=gr.themes.GoogleFont("Inter"),
)


def create_app() -> gr.Blocks:
    """Create the Gradio Blocks app."""
    with gr.Blocks(title="JARVIS AI") as app:

        gr.HTML(
            '<div id="jarvis-header">'
            "<h1>\U0001f916 JARVIS</h1>"
            '<p style="opacity:0.7; margin:0;">'
            "Hybrid Autonomous Personal AI \u2014 running locally on your machine"
            "</p></div>"
        )

        chatbot = gr.Chatbot(
            height=520,
            buttons=["copy", "copy_all"],
            layout="bubble",
            placeholder=(
                '<p style="font-size:1.2em; opacity:0.5;">'
                "\U0001f4ac H\u00e3y h\u1ecfi JARVIS b\u1ea5t c\u1ee9 \u0111i\u1ec1u g\u00ec...</p>"
            ),
        )

        with gr.Row():
            msg_input = gr.Textbox(
                placeholder="Nh\u1eadp tin nh\u1eafn...",
                show_label=False,
                scale=9,
                container=False,
                autofocus=True,
            )
            send_btn = gr.Button(
                "G\u1eedi", variant="primary", scale=1, min_width=80
            )

        with gr.Row():
            clear_btn = gr.Button(
                "\U0001f5d1\ufe0f Xo\u00e1 h\u1ed9i tho\u1ea1i", size="sm"
            )
            gr.HTML(
                f"<div id='jarvis-footer'>"
                f"Model: {Path(str(config.get('models.local.default', 'unknown'))).name} \u2022 "
                f"Context: {config.get('models.local.context_size', 4096)} tokens \u2022 "
                f"100% Local & Private \U0001f512"
                f"</div>"
            )

        # ── Event handlers ─────────────────────────────────────────
        def user_submit(user_message, history):
            if not user_message.strip():
                return "", history
            history = history + [
                {"role": "user", "content": user_message}
            ]
            return "", history

        def bot_respond(history):
            if not history or history[-1]["role"] != "user":
                yield history
                return

            user_message = _content_to_text(history[-1]["content"])
            prev_history = history[:-1]

            history = history + [{"role": "assistant", "content": ""}]

            for partial in stream_respond(user_message, prev_history):
                history[-1]["content"] = partial
                yield history

        msg_input.submit(
            fn=user_submit,
            inputs=[msg_input, chatbot],
            outputs=[msg_input, chatbot],
            queue=False,
        ).then(
            fn=bot_respond,
            inputs=[chatbot],
            outputs=[chatbot],
        )

        send_btn.click(
            fn=user_submit,
            inputs=[msg_input, chatbot],
            outputs=[msg_input, chatbot],
            queue=False,
        ).then(
            fn=bot_respond,
            inputs=[chatbot],
            outputs=[chatbot],
        )

        clear_btn.click(
            fn=lambda: [],
            outputs=[chatbot],
            queue=False,
        )

    return app


def main():
    """Launch the JARVIS web UI."""
    import argparse

    parser = argparse.ArgumentParser(description="JARVIS Web Chat UI")
    parser.add_argument(
        "--host", default="127.0.0.1", help="Host (default: 127.0.0.1)"
    )
    parser.add_argument(
        "--port", type=int, default=7860, help="Port (default: 7860)"
    )
    parser.add_argument(
        "--share", action="store_true", help="Create a public Gradio link"
    )
    args = parser.parse_args()

    print("=" * 50)
    print("  \U0001f916 JARVIS Web UI \u2014 Starting...")
    print("=" * 50)

    app = create_app()
    app.queue()
    app.launch(
        server_name=args.host,
        server_port=args.port,
        share=args.share,
        inbrowser=True,
        css=JARVIS_CSS,
        theme=JARVIS_THEME,
    )


if __name__ == "__main__":
    main()
