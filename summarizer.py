import logging
import os

log = logging.getLogger(__name__)

_pipeline = None
_model_failed = False


def _claude_summary(text):
    """Summarize article text using the Claude API (fastest tier).

    Returns the summary string, or None if the API key is missing,
    the SDK is unavailable, or any error occurs.
    """
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        return None

    try:
        import anthropic

        # Send at most the first 2000 words to keep the request lean.
        words = text.split()
        if len(words) > 2000:
            text = " ".join(words[:2000])

        client = anthropic.Anthropic(api_key=api_key)
        message = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=256,
            system="You are a news summarizer. Summarize the following article in exactly 2 sentences. Be concise and factual.",
            messages=[
                {"role": "user", "content": text},
            ],
        )
        summary = message.content[0].text.strip()
        return summary if summary else None
    except Exception as e:
        log.warning("Claude summarization failed: %s", e)
        return None


def _get_pipeline():
    global _pipeline, _model_failed
    if _model_failed:
        return None
    if _pipeline is not None:
        return _pipeline
    try:
        log.info("Loading summarization model (first run downloads ~1.6GB)...")
        from transformers import pipeline
        _pipeline = pipeline(
            "summarization",
            model="facebook/bart-large-cnn",
            device="cpu",
        )
        log.info("Model loaded on CPU.")
        return _pipeline
    except Exception as e:
        log.warning("Model loading failed entirely: %s", e)
        _model_failed = True
        return None


def _transformer_summary(text):
    pipe = _get_pipeline()
    if pipe is None:
        return None

    # Truncate to ~800 words for BART's 1024 token limit
    words = text.split()
    if len(words) > 800:
        text = " ".join(words[:800])

    if len(words) < 30:
        return None

    try:
        result = pipe(text, max_length=80, min_length=20, do_sample=False)
        return result[0]["summary_text"].strip()
    except Exception as e:
        log.warning("Transformer summarization failed: %s", e)
        return None


def _extractive_summary(text):
    try:
        import nltk
        try:
            sentences = nltk.sent_tokenize(text)
        except LookupError:
            nltk.download("punkt_tab", quiet=True)
            sentences = nltk.sent_tokenize(text)

        good = [s for s in sentences if len(s.split()) > 5]
        if len(good) >= 2:
            return good[0] + " " + good[1]
        elif good:
            return good[0]
        return None
    except Exception as e:
        log.warning("Extractive summarization failed: %s", e)
        return None


def _limit_to_two_sentences(text):
    """Trim output to at most 2 sentences."""
    import nltk
    try:
        sentences = nltk.sent_tokenize(text)
    except LookupError:
        nltk.download("punkt_tab", quiet=True)
        sentences = nltk.sent_tokenize(text)
    if len(sentences) > 2:
        return " ".join(sentences[:2])
    return text


def summarize(text, meta_description=None):
    """Try to summarize text using tiered strategies.
    Returns (summary, strategy_name) or (None, None).
    """
    if text:
        result = _claude_summary(text)
        if result:
            return _limit_to_two_sentences(result), "claude"

        result = _transformer_summary(text)
        if result:
            return _limit_to_two_sentences(result), "transformer"

        result = _extractive_summary(text)
        if result:
            return _limit_to_two_sentences(result), "extractive"

    if meta_description and len(meta_description) > 20:
        return _limit_to_two_sentences(meta_description), "meta"

    return None, None
