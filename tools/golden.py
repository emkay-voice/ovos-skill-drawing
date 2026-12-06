# Copyright 2026 emkay-voice
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Write the ovoscope golden utterances: test/end2end/golden_utterances_<lang>.jsonl.

    python tools/golden.py

One line per sentence in every .intent file, with the intent it should hit.
{category} becomes the language's word for animals, {thing} its name for a
cat - both real, so the line also works end to end.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL_ID = "ovos-skill-drawing.emkay-voice"


def main():
    out = ROOT / "test" / "end2end"
    out.mkdir(parents=True, exist_ok=True)
    for folder in sorted((ROOT / "locale").iterdir()):
        words = json.loads((folder / "drawings.json").read_text(encoding="utf-8"))
        fill = {"category": words["category.animals"].split("|")[0], "thing": words["cat"].split("|")[0]}
        lines = []
        for intent in sorted(folder.glob("*.intent")):
            for sentence in intent.read_text(encoding="utf-8").splitlines():
                if sentence.strip():
                    lines.append({"skill_id": SKILL_ID, "utterance": sentence.strip().format(**fill),
                                  "lang": folder.name, "intent_label": intent.name})
        (out / f"golden_utterances_{folder.name}.jsonl").write_text(
            "".join(json.dumps(l, ensure_ascii=False) + "\n" for l in lines), encoding="utf-8")
        print(folder.name, len(lines))


if __name__ == "__main__":
    main()
