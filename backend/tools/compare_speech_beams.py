"""Paired beam comparison. Synthetic by default; --manifest accepts consented recordings.

Manifest: JSON array of {"audio": "relative.wav", "text": "reference", "speaker": "id"}.
Run outside live traffic; this tool consumes the same CPU as speech requests.
"""
import argparse
import json
import os
from pathlib import Path
import statistics
import time
import tempfile

from app.voice import transcription
from app.arena.normalization import normalize_phrase


def tokens(text):
    return normalize_phrase(text).split()


def edit_distance(left, right):
    previous = list(range(len(right)+1))
    for i, a in enumerate(left, 1):
        current = [i]
        for j, b in enumerate(right, 1):
            current.append(min(current[-1]+1, previous[j]+1, previous[j-1]+(a != b)))
        previous = current
    return previous[-1]


def file_input(audio):
    """Control matching the former temporary-file path; consumed before cleanup."""
    from app.voice.audio import normalize_audio
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory)/'input.wav'
        path.write_bytes(normalize_audio(audio))
        segments, _ = transcription._get_model().transcribe(str(path), language='vi',
            beam_size=transcription.decoder_beam_size())
        return ''.join(segment.text for segment in segments).strip()


def compare_inputs(clips, repeats):
    transcription._faster_whisper(clips[0][1])
    rows = []
    for repeat in range(repeats):
        for i, (expected, audio, speaker) in enumerate(clips):
            order = [('file', file_input), ('memory', transcription._faster_whisper)]
            if (i+repeat) % 2:
                order.reverse()
            pair = {}
            for mode, decode in order:
                started = time.perf_counter()
                actual = decode(audio)
                pair[mode] = actual
                rows.append({'mode': mode, 'sample': i, 'repeat': repeat, 'speaker': speaker,
                    'elapsed_s': round(time.perf_counter()-started, 4),
                    'edits': edit_distance(tokens(expected), tokens(actual)),
                    'words': len(tokens(expected))})
            if pair['file'] != pair['memory']:
                raise RuntimeError(f'Input-path transcript mismatch at synthetic sample {i}')
    return {'paired_transcripts_equal': True, 'model': os.getenv('WHISPER_MODEL', 'base'),
        'beam_size': transcription.decoder_beam_size(), 'rows': rows,
        'summary': [{'mode': mode, 'median_s': statistics.median(r['elapsed_s'] for r in rows if r['mode']==mode),
            'edits': sum(r['edits'] for r in rows if r['mode']==mode),
            'words': sum(r['words'] for r in rows if r['mode']==mode)} for mode in ('file', 'memory')]}

SAMPLES = [
    "Alo, tôi đang nghe đây.",
    "Tôi không cung cấp mã xác thực cho người lạ.",
    "Tôi sẽ tự gọi tổng đài để kiểm tra thông tin.",
    "Bạn có thể cho tôi biết tên đơn vị được không?",
    "Tôi chưa chuyển tiền và cũng không bấm vào đường link.",
    "Để tôi xem lại, tôi chưa đồng ý làm theo.",
    "Tôi sẽ làm theo hướng dẫn.",
    "Không, tôi sẽ không làm theo hướng dẫn.",
    "Tôi chưa nhận được mã xác thực.",
    "Tôi muốn kết thúc cuộc gọi này.",
    "Để tôi hỏi người nhà trước đã.",
    "Tôi nghi ngờ đây là một cuộc gọi lừa đảo.",
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--repeats", type=int, default=2)
    parser.add_argument('--compare-inputs', action='store_true', help='Compare old temporary-file and in-memory input with the same beam.')
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("repeats must be positive")
    if args.manifest:
        samples = json.loads(args.manifest.read_text(encoding="utf-8"))
        clips = [(row["text"], (args.manifest.parent / row["audio"]).read_bytes(), row["speaker"]) for row in samples]
        dataset = "provided-recordings"
    else:
        from app.voice.synthesis import text_to_speech
        voices = ["ngoc-lan", "minh-anh", "quang-huy"]
        clips = [(text, text_to_speech(text, voices[i % 3]), voices[i % 3]) for i, text in enumerate(SAMPLES)]
        dataset = "synthetic-piper-12-phrases-3-voices"
    if not clips:
        parser.error("empty dataset")
    if args.compare_inputs:
        result = {'dataset': dataset, **compare_inputs(clips, args.repeats)}
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps({k: v for k, v in result.items() if k != 'rows'}, ensure_ascii=False), flush=True)
        return
    for beam in (5, 3, 1):
        transcription._faster_whisper(clips[0][1], beam_size=beam)
    rows = []
    for repeat in range(args.repeats):
        for i, (expected, audio, speaker) in enumerate(clips):
            order = [5, 3, 1]
            shift = (repeat + i) % 3
            for beam in order[shift:] + order[:shift]:
                started = time.perf_counter()
                actual = transcription._faster_whisper(audio, beam_size=beam)
                rows.append(dict(beam=beam, repeat=repeat, sample=i, speaker=speaker,
                                 expected=expected, actual=actual,
                                 elapsed_s=round(time.perf_counter() - started, 4),
                                 edits=edit_distance(tokens(expected), tokens(actual)), words=len(tokens(expected))))
    summary = []
    for beam in (5, 3, 1):
        selected = [row for row in rows if row["beam"] == beam]
        times = sorted(row["elapsed_s"] for row in selected)
        summary.append(dict(beam=beam, runs=len(selected), median_s=statistics.median(times),
                            max_s=max(times), edits=sum(row["edits"] for row in selected),
                            words=sum(row["words"] for row in selected)))
    report = dict(dataset=dataset, model=os.getenv("WHISPER_MODEL", "base"),
                  compute_type=os.getenv("WHISPER_COMPUTE_TYPE", "int8"), cpu_threads=2,
                  repeats=args.repeats, distinct_clips=len(clips), summary=summary, rows=rows)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"dataset": dataset, "summary": summary}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
