/*
 Represents a single milestone in the mission timeline
 used to calculate Mission Elapsed Time (MET)
 */
export interface MissionEvent {
    id: string;
    label: string; // Name displayed in the clock widget.
    timestamp: string; // Reference timestamp in ISO UTC format.
}


// Returning an ISO UTC timestamp offset by a given number of minutes from the moment the application loads
const minutesFromNow = (minutes: number): string =>
    new Date(Date.now() + minutes * 60_000).toISOString();

/*
 Predefined mission timeline milestones for calculating MET
 Timestamps are generated dynamically relative to application load time
 so that both elapsed and countdown states are demonstrable
 */
// TODO: demo data only. Replace with real mission times (config file or server) before use.
export const MISSION_EVENTS: MissionEvent[] = [
    {
        id: 'launch',
        label: 'Launch',
        timestamp: minutesFromNow(-135),
    },
    {
        id: `payload-separation`,
        label: `Payload Separation`,
        timestamp: minutesFromNow(-70),
    },
    {
        id: `solar-array-deployment`,
        label: `Solar Array Deployment`,
        timestamp: minutesFromNow(-10),
    },
    {
        id: `commissioning-start`,
        label: `Commissioning begins`,
        timestamp: minutesFromNow(-1),
    },
    {
        id: `next-ground-pass`,
        label: `Next Ground Pass`,
        timestamp: minutesFromNow(35),
    }
]

// id of the milestone selected as default when there are no saved settings
export const DEFAULT_MISSION_EVENT_ID = 'launch';