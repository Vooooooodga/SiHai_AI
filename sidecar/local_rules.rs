// 4.6.2 only. Parse the user's four installed text files in memory.
// The package contains neither those files nor any reconstructed base rules.
use std::collections::BTreeSet;

pub const VALUE: &str = "script_values/09_script_values_forceofwill.txt";
pub const PATHS: [&str; 4] = [
    VALUE,
    "situations/02_deficit_situations.txt",
    "situations/02_strategic_situations.txt",
    "inline_scripts/situations/revolt_monthly_progress.txt",
];
const DEFICITS: [&str; 8] = [
    "situation_energy_deficit",
    "situation_mineral_deficit",
    "situation_food_deficit",
    "situation_consumer_goods_deficit",
    "situation_alloys_deficit",
    "situation_rare_crystals_deficit",
    "situation_volatile_motes_deficit",
    "situation_exotic_gases_deficit",
];
const IDEOLOGY: &str = "ideological_strength_difficulty_bonus";
type Check<T> = Result<T, &'static str>;

#[derive(Clone, Copy)]
struct Token<'a> {
    word: &'a str,
    start: usize,
    end: usize,
}

// All slices use byte boundaries. Ignore comments but never interpret quoted
// strings, localisation, or brace characters in comments as script.
fn tokens(text: &str) -> Check<Vec<Token<'_>>> {
    let b = text.as_bytes();
    let mut i = if text.starts_with('\u{feff}') { 3 } else { 0 };
    let mut result = Vec::new();
    while i < b.len() {
        let start = i;
        match b[i] {
            b'#' => {
                while i < b.len() && b[i] != b'\n' {
                    i += 1;
                }
                continue;
            }
            x if x.is_ascii_whitespace() => {
                i += 1;
                continue;
            }
            b'"' => {
                i += 1;
                loop {
                    match b.get(i) {
                        Some(b'"') => {
                            i += 1;
                            break;
                        }
                        Some(b'\\') => i += 2,
                        Some(_) => i += 1,
                        None => return Err("unterminated string in installed rules"),
                    }
                }
            }
            b'{' | b'}' | b'=' | b'<' | b'>' => i += 1,
            _ => {
                while i < b.len() && !b[i].is_ascii_whitespace() && !b"#\"{}=<>".contains(&b[i]) {
                    i += 1;
                }
            }
        }
        if result.len() >= 100_000 {
            return Err("installed rule token limit exceeded");
        }
        result.push(Token {
            word: &text[start..i],
            start,
            end: i,
        });
    }
    Ok(result)
}

fn difficulty_pair(block: &[&str]) -> Option<usize> {
    for (tier, desc, mult, index) in [
        (0, "civilian_difficulty", "0.1", "0"),
        (1, "cadet_difficulty", "0.5", "1"),
    ] {
        if block
            == [
                "desc",
                "=",
                desc,
                "mult",
                "=",
                mult,
                "situation_monthly_progress",
                ">",
                "0",
                "is_difficulty",
                "=",
                index,
                "owner",
                "=",
                "{",
                "is_ai",
                "=",
                "no",
                "}",
            ]
        {
            return Some(tier);
        }
    }
    None
}

// An unexpected count, changed owner, new guard, or moved clause stops
// preparation. Never broaden a match by looking only for the difficulty name.
pub fn adjusted(path: &str, bytes: &[u8]) -> Check<(Vec<u8>, usize)> {
    let kind = PATHS
        .iter()
        .position(|x| *x == path)
        .ok_or("unsupported rule path")?;
    let text = std::str::from_utf8(bytes).map_err(|_| "invalid rule encoding")?;
    let input = tokens(text)?;
    let words: Vec<_> = input.iter().map(|t| t.word).collect();
    let mut stack: Vec<(usize, &str)> = Vec::new();
    let mut seen = BTreeSet::new();
    let mut edits = Vec::new();
    for (i, &word) in words.iter().enumerate() {
        if word == "{" {
            if stack.len() >= 128 {
                return Err("installed rule nesting limit exceeded");
            }
            let name = if i >= 2 && words[i - 1] == "=" {
                words[i - 2]
            } else {
                ""
            };
            stack.push((i, name));
        } else if word == "}" {
            let (open, key) = stack
                .pop()
                .ok_or("unmatched closing brace in installed rules")?;
            if kind == 0 && key == IDEOLOGY && stack.is_empty() {
                let block = &words[open + 1..i];
                if block
                    != [
                        "modifier",
                        "=",
                        "{",
                        "add",
                        "=",
                        "0.5",
                        "is_difficulty",
                        "=",
                        "0",
                        "is_ai",
                        "=",
                        "no",
                        "}",
                        "modifier",
                        "=",
                        "{",
                        "add",
                        "=",
                        "0.25",
                        "is_difficulty",
                        "=",
                        "1",
                        "is_ai",
                        "=",
                        "no",
                        "}",
                    ]
                {
                    return Err("unrecognized player ideology bonuses");
                }
                edits.push((input[open].end, input[i].start, " base = 0 "));
            } else if kind != 0 && key == "modifier" {
                let Some(tier) = difficulty_pair(&words[open + 1..i]) else {
                    continue;
                };
                let subject = match (kind, stack.as_slice()) {
                    (1, [(_, s), (_, "monthly_progress")]) if DEFICITS.contains(s) => *s,
                    (2, [(_, "situation_machine_uprising"), (_, "monthly_progress")]) => "machine",
                    (3, []) => "revolt",
                    _ => return Err("unexpected player progress scope"),
                };
                if !seen.insert((subject, tier)) {
                    return Err("duplicate player progress clause");
                }
                edits.push((input[open - 2].start, input[i].end, ""));
            }
        }
    }
    let count = [1, 16, 2, 2][kind];
    if !stack.is_empty()
        || edits.len() != count
        || words.iter().filter(|&&w| w == "is_difficulty").count()
            != if kind == 0 { 2 } else { count }
    {
        return Err("expected 4.6.2 difficulty clauses missing or changed");
    }
    let mut output = Vec::with_capacity(bytes.len());
    let mut cursor = 0;
    for (start, end, replacement) in edits {
        output.extend_from_slice(&bytes[cursor..start]);
        output.extend_from_slice(replacement.as_bytes());
        // Keep original line numbers in game diagnostics.
        output.extend(
            bytes[start..end]
                .iter()
                .filter(|&&c| c == b'\r' || c == b'\n'),
        );
        cursor = end;
    }
    output.extend_from_slice(&bytes[cursor..]);
    Ok((output, count))
}
