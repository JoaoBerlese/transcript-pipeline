"""Turn a transcript record (the dict saved as JSON) into readable Markdown."""


def timestamp(seconds: float) -> str:
    total = int(seconds)
    return f"{total // 3600:02d}:{total % 3600 // 60:02d}:{total % 60:02d}"


def to_markdown(record: dict) -> str:
    source = record["source"]
    tx = record["transcription"]
    detected = sorted({lang for chunk in record["chunks"] for lang in chunk.get("languages", [])})

    lines = [f"# Transcript — {source['file']}", ""]
    if not record["complete"]:
        lines += [
            f"> **INCOMPLETE:** transcription stopped at chunk {len(record['chunks']) + 1} "
            f"of {tx['chunk_count']}: {record['error']}",
            "",
        ]
    lines += [
        f"- Source: `{source['file']}` ({timestamp(source['duration_seconds'])})",
        f"- SHA-256: `{source['sha256']}`",
        *([f"- Speakers (one per track): {', '.join(tx['speakers'])}"] if tx.get("speakers") else []),
        f"- Model: {tx['model']}",
        f"- Languages: {', '.join(detected) or 'not detected'}",
        f"- Transcribed at: {tx['created_at']}",
        "",
        "---",
        "",
    ]
    for chunk in record["chunks"]:
        text = chunk["text"].strip()
        if "speaker" in chunk:  # multi-track: one line per turn
            if text:
                lines += [f"[{timestamp(chunk['start'])}] **{chunk['speaker']}:** {text}", ""]
        else:
            lines += [f"[{timestamp(chunk['start'])}]", "", text, ""]
    return "\n".join(lines)
