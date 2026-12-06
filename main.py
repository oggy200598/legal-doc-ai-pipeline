"""Command-line entry point. Mock mode is the default."""

import argparse
import json
from pathlib import Path

from dotenv import load_dotenv

from src.anonymizer import anonymize
from src.extractor import extract_text
from src.summarizer import summarize


def main() -> int:
    load_dotenv(Path(__file__).parent / ".env", override=False)
    parser = argparse.ArgumentParser(description="Extract, pseudonymize and summarize PDF/DOCX files.")
    parser.add_argument("document", nargs="?", type=Path, default=Path("sample_docs/sample_contract.docx"))
    parser.add_argument("--mode", choices=("mock", "api"), default="mock")
    parser.add_argument("--output-dir", type=Path, default=Path("output"))
    args = parser.parse_args()
    try:
        text, mapping = anonymize(extract_text(args.document))
        # One directory per run avoids accidental replacement of previous results.
        from datetime import datetime, timezone
        from tempfile import mkdtemp

        args.output_dir.mkdir(parents=True, exist_ok=True)
        run_dir = Path(mkdtemp(prefix=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ_"),
                               dir=args.output_dir))
        (run_dir / "anonymized.txt").write_text(text, encoding="utf-8")
        (run_dir / "mapping.json").write_text(json.dumps(mapping, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Local results: {run_dir.resolve()}")
        summary = summarize(text, mode=args.mode)
        (run_dir / "summary.md").write_text(summary, encoding="utf-8")
        print(f"Completed ({args.mode}); {len(mapping)} unique PII values replaced.")
        return 0
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"Pipeline failed: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
