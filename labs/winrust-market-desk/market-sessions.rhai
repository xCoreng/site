// name: Market sessions
// author: xcoreng
// description: B3, NYSE and LSE cash sessions on the bar, from a PC clock set to Sao Paulo time
// permissions:

// 0 = Sunday (Sakamoto's method)
fn weekday(y, m, d) {
    let t = [0, 3, 2, 5, 0, 3, 5, 1, 4, 6, 2, 4];
    if m < 3 { y -= 1; }
    (y + y / 4 - y / 100 + y / 400 + t[m - 1] + d) % 7
}

// day of the month of the n-th Sunday
fn nth_sunday(y, m, n) {
    1 + (7 - weekday(y, m, 1)) % 7 + 7 * (n - 1)
}

// day of the month of the last Sunday of a 31-day month
fn last_sunday(y, m) {
    31 - weekday(y, m, 31)
}

// United States: second Sunday of March to first Sunday of November
fn us_summer(y, m, d) {
    if m == 3 { return d >= nth_sunday(y, 3, 2); }
    if m == 11 { return d < nth_sunday(y, 11, 1); }
    m > 3 && m < 11
}

// United Kingdom: last Sunday of March to last Sunday of October
fn uk_summer(y, m, d) {
    if m == 3 { return d >= last_sunday(y, 3); }
    if m == 10 { return d < last_sunday(y, 10); }
    m > 3 && m < 10
}

fn state(minute, open, close, closed_day) {
    if closed_day { return "off"; }
    if minute >= open && minute < close { "ON" } else { "off" }
}

widget "Markets" 30.sec {
    let test = setting("test_now", "");            // lab only: "2027-01-04 10:30"
    let stamp = if test == "" { now() } else { test };
    let y = stamp.sub_string(0, 4).parse_int();
    let m = stamp.sub_string(5, 2).parse_int();
    let d = stamp.sub_string(8, 2).parse_int();
    let minute = stamp.sub_string(11, 2).parse_int() * 60 + stamp.sub_string(14, 2).parse_int();
    let day = stamp.sub_string(0, 10);

    let wd = weekday(y, m, d);
    let weekend = wd == 0 || wd == 6;
    let us = us_summer(y, m, d);
    let uk = uk_summer(y, m, d);

    // minutes after midnight in Sao Paulo (UTC-3)
    let b3_close = if us { 17 * 60 } else { 18 * 60 };          // includes the closing call
    let ny_open = if us { 10 * 60 + 30 } else { 11 * 60 + 30 }; // 09:30 New York
    let ny_close = if us { 17 * 60 } else { 18 * 60 };          // 16:00 New York
    let ld_open = if uk { 4 * 60 } else { 5 * 60 };             // 08:00 London
    let ld_close = ld_open + 8 * 60 + 30;                       // 16:30 London

    // 2027 exchange holidays; read before the weekend test, so the lines reach the settings file on any day
    let b3_days = setting("b3_holidays", ["2027-01-01", "2027-02-08", "2027-02-09", "2027-03-26", "2027-04-21", "2027-05-27",
        "2027-09-07", "2027-10-12", "2027-11-02", "2027-11-15", "2027-12-24", "2027-12-31"]);
    let ny_days = setting("ny_holidays", ["2027-01-01", "2027-01-18", "2027-02-15", "2027-03-26", "2027-05-31",
        "2027-06-18", "2027-07-05", "2027-09-06", "2027-11-25", "2027-12-24"]);
    let ld_days = setting("ld_holidays", ["2027-01-01", "2027-03-26", "2027-03-29", "2027-05-03", "2027-05-31",
        "2027-08-30", "2027-12-27", "2027-12-28"]);

    let b3 = state(minute, 10 * 60, b3_close, weekend || b3_days.contains(day));
    let ny = state(minute, ny_open, ny_close, weekend || ny_days.contains(day));
    let ld = state(minute, ld_open, ld_close, weekend || ld_days.contains(day));

    `B3 ${b3} | NY ${ny} | LDN ${ld}`
}
