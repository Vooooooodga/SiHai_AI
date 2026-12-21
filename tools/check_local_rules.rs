// Read actual installed rules only. No launcher, game, save, or profile writes.
#[path = "../sidecar/local_rules.rs"]
mod local_rules;
use std::{env, fs, path::PathBuf};

// Independent line check on the shipping 4.6.2 text. No lexer or spans
// shared with the launcher. Nothing outside these lines may change.
fn verify_lines(rel: &str, before: &str, after: &str, count: usize) {
    let input: Vec<_> = before.split_inclusive('\n').collect();
    let result: Vec<_> = after.split_inclusive('\n').collect();
    assert_eq!(input.len(), result.len());
    let mut edits = 0;
    let mut i = 0;
    while i < input.len() {
        if input[i] == result[i] {
            i += 1;
            continue;
        }
        let ideology = rel == local_rules::VALUE;
        let len = if ideology { 11 } else { 9 };
        if ideology {
            assert_eq!(input[i].trim(), "ideological_strength_difficulty_bonus = {");
            assert_eq!(
                result[i].trim(),
                "ideological_strength_difficulty_bonus = { base = 0"
            );
            assert_eq!(input[i + len].trim(), "}");
        } else {
            assert_eq!(input[i].trim(), "modifier = {");
            assert!(matches!(
                input[i + 1].trim(),
                "desc = civilian_difficulty" | "desc = cadet_difficulty"
            ));
            assert_eq!(input[i + len - 1].trim(), "}");
        }
        for line in i..i + len {
            let original = input[line];
            let current = result[line];
            assert_eq!(original.ends_with("\r\n"), current.ends_with("\r\n"));
            if !ideology || line != i {
                assert!(current.trim().is_empty());
            }
        }
        edits += 1;
        i += len;
    }
    assert_eq!(edits, count);
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let game = PathBuf::from(env::args_os().nth(1).ok_or("4.6.2 install required")?);
    for rel in local_rules::PATHS {
        let source = fs::read(game.join("common").join(rel))?;
        let (out, count) = local_rules::adjusted(rel, &source)?;
        let text = std::str::from_utf8(&out)?;
        verify_lines(rel, std::str::from_utf8(&source)?, text, count);
        assert_eq!(
            out.iter().filter(|&&c| c == b'\n').count(),
            source.iter().filter(|&&c| c == b'\n').count()
        );
        if rel == local_rules::VALUE {
            assert_eq!(
                text.split_whitespace()
                    .collect::<Vec<_>>()
                    .join(" ")
                    .matches("ideological_strength_difficulty_bonus = { base = 0 }")
                    .count(),
                1
            );
        }
        println!(
            "{rel}: {count} changes, {} original bytes, {} resulting bytes",
            source.len(),
            out.len()
        );
    }
    Ok(())
}
