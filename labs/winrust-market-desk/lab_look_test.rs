
// appended by the xCoreng lab to common/src/style/themes.rs
#[cfg(test)]
mod xcoreng_lab {
    use super::*;

    #[test]
    fn market_desk_look_round_trips() {
        let dir = std::env::var("XC_DIR").unwrap();
        let line = std::fs::read_to_string(format!("{dir}/market-desk.themes.txt")).unwrap();
        let code = std::fs::read_to_string(format!("{dir}/market-desk.look-code.txt")).unwrap();
        let look = Theme::parse(line.trim_end_matches('\n')).expect("line parses");
        println!("XC name={} style={} opacity={}", look.name, look.style.name(), look.opacity);
        println!("XC code={}", look.share_code());
        assert_eq!(look.style.name(), "dock");
        assert!(look.colors.iter().all(|&c| c != u32::MAX), "all eight colours set");
        assert_eq!(Theme::from_share_code(&code), Some(look.clone()));
        assert_eq!(look.share_code(), code.trim());
        // what a typo does
        let typo = Theme::parse("X\tneon\t95\tbg=ZZZZZZ;").unwrap();
        println!("XC unknown style becomes={} bad colour ignored={}", typo.style.name(), typo.colors[0] == u32::MAX);
        println!("XC spaces instead of tabs parse={}", Theme::parse("X dock 95 bg=0B1640;").is_some());
    }
}
