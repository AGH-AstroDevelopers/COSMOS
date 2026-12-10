import { useEffect, useState } from "react";
import { useSourceStatus } from "../../hooks/useSourceStatus";
import "./UtcClock.css";
import {DEFAULT_MISSION_EVENT_ID, MISSION_EVENTS} from "./MetSettings.tsx";

// Day of the year (1-366) in UTC, the way mission control screens often show it
function dayOfYear(date: Date): number {
    const startOfYear = Date.UTC(date.getUTCFullYear(), 0, 0);
    return Math.floor((date.getTime() - startOfYear) / 86_400_000);
}

/*
 Formats the difference between the current UTC timestamp and a reference mission milestone
 Uses '+' for elapsed time after the event and '-' for countdowns to upcoming events
 */
function formatMET(now: number,eventTimeStamp: string): string {
    const target = new Date(eventTimeStamp).getTime();
    const diff = now - target;
    const prefix = diff >= 0 ? '+' : '-';

    const totalSeconds = Math.floor(Math.abs(diff) / 1000);
    const totalMinutes = Math.floor(totalSeconds / 60);
    const totalHours = Math.floor(totalMinutes / 60);


    const days = Math.floor(totalHours / 24);
    const hours = totalHours % 24;
    const minutes = totalMinutes % 60;
    const seconds = totalSeconds % 60;

    return `${prefix} ${days}d : ${hours}h : ${minutes}m : ${seconds}s`;
}


/* Info block below the top bar:
 * - current UTC time (displayed to the second)
 * - source selected on the server:
 *   "-" = none selected
 *   grey = selected but not sending data
 *   green = sending data
 *
 * NOTE: The clock displays the device's local time converted to UTC.
 */
// TODO: persist the selected milestone (usePersistentState).
function UtcClock() {
    const [now, setNow] = useState(() => new Date());
    const [selectedEventId, setSelectedEventId] = useState<string>(DEFAULT_MISSION_EVENT_ID);
    const { sourceId, sending } = useSourceStatus();

    useEffect(() => {
        // Ticks twice a second so a second is never skipped on screen
        const timer = window.setInterval(() => setNow(new Date()), 500);
        return () => window.clearInterval(timer);
    }, []);

    const iso = now.toISOString();           // e.g. 2026-10-26T21:45:12.345Z
    const date = iso.slice(0, 10);           // 2026-10-26
    const time = iso.slice(11, 19);          // 21:45:12

    // selected milestone or first entry if not found
    const activeEvent = MISSION_EVENTS.find(
        (event) => event.id === selectedEventId) ?? MISSION_EVENTS[0];
    const metDisplay = formatMET(now.getTime(), activeEvent.timestamp);

    return (
        <div className="utcClock">
            <div className="utcClockTime">{time} <span>UTC</span></div>
            <div className="utcClockDate">{date} · DOY {dayOfYear(now)}</div>
            <div className="met">
                <span>MET</span>
                <div className="metSelector">
                    <select value={selectedEventId} onChange={(e) => setSelectedEventId(e.target.value)}>
                        {MISSION_EVENTS.map((event) => (
                            <option key={event.id} value={event.id}>
                                {event.label}
                            </option>
                        ))}
                    </select>
                </div>
                <div className="metTime">{metDisplay} </div>

            </div>
            <div className="utcClockSource">
                <span className="sourceLabel">Source:</span> {sourceId ?? "-"}
                {sourceId && <span className={`sourceDot ${sending ? "receiving" : "idle"}`} />}
            </div>
        </div>
    );
}

export default UtcClock;