from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from typing import Any

DEFAULT_KWS_CONFIG: dict[str, Any] = {
    "sample_rate": 16000,
    "num_threads": 4,
    "max_active_paths": 4,
    "blocksize": 512,
    "feature_dim": 80,
    "num_trailing_blanks": 1,
    "keywords_score": 1.5,
    "keywords_threshold": 0.2,
    "target_volume": 0.3,
    "max_gain": 15.0,
}


@dataclass
class Binding:
    name: str
    tokens: str
    actions: list[Any]
    score: float | None = None
    threshold: float | None = None


@dataclass
class Profile:
    name: str
    kws: dict[str, Any] = field(default_factory=dict)
    vad: dict[str, Any] = field(default_factory=dict)
    bindings: list[Binding] = field(default_factory=list)


class ProfileStore:
    def __init__(self, profiles_dir: str = "./profiles"):
        self.profiles_dir = profiles_dir
        self.window_rules_path = os.path.join(self.profiles_dir, "window_rules.json")

    def _profile_path(self, name: str) -> str:
        filename = name if name.endswith(".json") else f"{name}.json"
        return os.path.join(self.profiles_dir, filename)

    def _coerce_binding(self, item: Binding | dict[str, Any]) -> Binding:
        if isinstance(item, Binding):
            return item
        return Binding(
            name=item["name"],
            tokens=item.get("tokens", ""),
            actions=item.get("actions", []),
            score=item.get("score"),
            threshold=item.get("threshold"),
        )

    def list_profiles(self) -> list[str]:
        if not os.path.isdir(self.profiles_dir):
            return []
        names: list[str] = []
        for filename in os.listdir(self.profiles_dir):
            if not filename.endswith(".json"):
                continue
            if filename == "window_rules.json":
                continue
            names.append(os.path.splitext(filename)[0])
        return sorted(names)

    def load_profile(self, name: str) -> Profile:
        path = self._profile_path(name)
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)
        bindings = [self._coerce_binding(item) for item in raw.get("bindings", [])]
        kws = dict(DEFAULT_KWS_CONFIG)
        kws.update(raw.get("kws", {}))
        return Profile(
            name=raw.get("name", os.path.splitext(os.path.basename(path))[0]),
            kws=kws,
            vad=raw.get("vad", {}),
            bindings=bindings,
        )

    def save_profile(self, profile: Profile) -> None:
        os.makedirs(self.profiles_dir, exist_ok=True)
        data = {
            "version": 1,
            "name": profile.name,
            "kws": profile.kws,
            "vad": profile.vad,
            "bindings": [
                {
                    "name": b.name,
                    "tokens": b.tokens,
                    "actions": b.actions,
                    "score": b.score,
                    "threshold": b.threshold,
                }
                for b in profile.bindings
            ],
        }
        with open(self._profile_path(profile.name), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=4)

    def build_keywords_file(self, profile: Profile, output_path: str) -> None:
        parent = os.path.dirname(output_path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        lines: list[str] = []
        for binding in profile.bindings:
            if not binding.tokens:
                continue
            parts = [binding.tokens]
            if binding.score is not None:
                parts.append(f":{binding.score}")
            if binding.threshold is not None:
                parts.append(f"#{binding.threshold}")
            safe_name = binding.name.replace(" ", "_")
            parts.append(f"@{safe_name}")
            lines.append(" ".join(parts))
        with open(output_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
            if lines:
                f.write("\n")

    def build_macros_dict(self, profile: Profile) -> dict[str, list[Any]]:
        result: dict[str, list[Any]] = {}
        for binding in profile.bindings:
            if not binding.actions:
                continue
            safe_name = binding.name.replace(" ", "_")
            result[safe_name] = binding.actions
        return result

    def migrate_legacy(
        self,
        skills_file: str,
        keywords_file: str,
        profile_name: str = "default",
    ) -> Profile:
        macros: dict[str, list[Any]] = {}
        if os.path.exists(skills_file):
            with open(skills_file, "r", encoding="utf-8") as f:
                macros = json.load(f)

        keyword_map: dict[str, list[dict[str, Any]]] = {}
        if os.path.exists(keywords_file):
            with open(keywords_file, "r", encoding="utf-8") as f:
                for raw_line in f:
                    line = raw_line.strip()
                    if not line or "@" not in line:
                        continue
                    left, right = line.split("@", 1)
                    name = re.sub(r"_\d+$", "", right.strip())

                    score_match = re.search(r"(?:^|\s):([0-9.]+)(?:\s|$)", left)
                    threshold_match = re.search(r"(?:^|\s)#([0-9.]+)(?:\s|$)", left)

                    tokens = re.sub(r"\s*:[0-9.]+", "", left)
                    tokens = re.sub(r"\s*#[0-9.]+", "", tokens)
                    tokens = " ".join(tokens.split())

                    entry = {
                        "tokens": tokens,
                        "score": float(score_match.group(1)) if score_match else None,
                        "threshold": float(threshold_match.group(1)) if threshold_match else None,
                    }
                    keyword_map.setdefault(name, []).append(entry)

        bindings: list[Binding] = []
        all_names = sorted(set(macros.keys()) | set(keyword_map.keys()))
        for name in all_names:
            kw_entries = keyword_map.get(name, [{}])
            # Use the first alias as the primary binding; additional aliases
            # become extra bindings with the same name (sherpa-onnx supports
            # multiple keyword lines for the same @name).
            for i, kw in enumerate(kw_entries):
                bindings.append(Binding(
                    name=name,
                    tokens=kw.get("tokens", ""),
                    actions=macros.get(name, []) if i == 0 else [],
                    score=kw.get("score"),
                    threshold=kw.get("threshold"),
                ))
        return Profile(name=profile_name, kws=dict(DEFAULT_KWS_CONFIG), bindings=bindings)

    def load_window_rules(self) -> list[dict]:
        if not os.path.exists(self.window_rules_path):
            return []
        with open(self.window_rules_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data.get("rules", [])

    def match_window_title(self, title: str) -> str | None:
        for rule in self.load_window_rules():
            pattern = rule.get("pattern")
            profile_name = rule.get("profile")
            if not pattern or not profile_name:
                continue
            try:
                if re.search(pattern, title, re.IGNORECASE):
                    return profile_name
            except re.error:
                continue
        return None
