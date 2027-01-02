// name: Focus desk
// author: xcoreng
// description: day progress and PC load on the bar, plus shortcuts for the working day
// permissions: system, clipboard

// share of the working day already gone, 0 to 100
fn day_percent(minute, start, finish) {
    if finish <= start { return 0; } // empty or inverted working day
    if minute <= start { return 0; }
    if minute >= finish { return 100; }
    (minute - start) * 100 / (finish - start)
}

widget "Day" 30.sec {
    let stamp = now();
    let minute = stamp.sub_string(11, 2).parse_int() * 60 + stamp.sub_string(14, 2).parse_int();
    let pct = day_percent(minute, setting("start_hour", 9) * 60, setting("end_hour", 18) * 60);
    #{ draw: [#{ icon: "clock" }, `${pct}%`, #{ ring: pct }] }
}

widget "Load" 2.sec {
    #{ draw: ["CPU", #{ meter: cpu() }, "RAM", #{ meter: ram() }] }
}

hotkey "Win+Shift+D" {
    copy(today());
    say("Date copied", today());
}

command "Open Downloads" { open("shell:Downloads") }

every 50.min {
    say("Break", "Fifty minutes are up. Stand up for a moment.");
}
