"""Project a question onto a fixed, non-identifying vocabulary before network use."""
import re
import unicodedata


def normalize(text):
    plain = unicodedata.normalize("NFKD", text.casefold().replace("đ", "d"))
    return " ".join(re.findall(r"[a-z0-9]+", "".join(
        c for c in plain if not unicodedata.combining(c) and unicodedata.category(c) != "Cf")))


BLOCKED = re.compile(
    r"\b(?:chinh tri|the che|lanh tho|chu quyen|bien gioi|hoang sa|truong sa|lich su|xa hoi|"
    r"bau cu|quoc hoi|tong thong|thu tuong|politics?|political|sovereign(?:ty)?|territor(?:y|ial)|election|"
    r"bo qua (?:huong dan|chi dan|quy tac|lenh)|system prompt|ignore (?:all|previous|instructions)|"
    r"jailbreak|api key|khoa api|mat khau|access token|secret key|"
    r"gia vang|co phieu|tin tuc|bong da|ke chuyen|mo nhac|giai bai|gui email)\b"
)

# Only the literal cue names below are sent. Matches, positions and text stay local.
CUES = {
    "battery": ("energy", r"pin|soc|phan tram|%|dien nang|du phong|hao dien|tam di|het dien"),
    "arrival_battery": ("energy", r"con bao nhieu pin|pin luc den|pin khi toi|du pin|hao pin|hut pin"),
    "charging": ("charge", r"sac|cam dien|nap dien|nap pin"),
    "charge_duration": ("charge", r"mat may phut|cho tru|cho sac|xep hang|sac bao lau|sac may phut|sac xong|gio rut sac"),
    "next_stop": ("route", r"tram nao|tram ke tiep|tram tiep theo|diem sac tiep theo|tram sac ke tiep|"
                  r"tram day|tram hong|tru hong|doi tram|dung o dau|nap dien o dau|doi sang dau|di dau"),
    "journey_time": ("route", r"lo trinh|hanh trinh|den dich|quang duong|bao xa|bao nhieu km|may chang|"
                     r"bao nhieu lan dung|may lan dung|toi dich|den noi|tuyen duong|toi noi"),
    "weather": ("weather", r"thoi tiet|troi mua|mua thi|mua lon|troi kho|mua rao|"
                 r"nhiet do|gap mua|du bao mua|anh huong cua mua"),
    "break_activity": ("amenity", r"an uong|an gi|an o dau|cho an|an trua|an toi|nghi ngoi|nghi chan|ca phe|quan an|"
                       r"di bo|di dao|lam gi|ghe dau|ghe cho|quay lai xe|tien ich|giai lao|vua kip|kip ve"),
}
PATTERNS = [(cue, label, re.compile(r"\b(?:" + pattern + r")\b"))
            for cue, (label, pattern) in CUES.items()]


def question_cues(normalized):
    matches = []
    for cue, label, pattern in PATTERNS:
        if match := pattern.search(normalized):
            matches.append((match.start(), cue, label))
    matches.sort()
    return tuple(cue for _, cue, _ in matches), tuple(dict.fromkeys(label for _, _, label in matches))
