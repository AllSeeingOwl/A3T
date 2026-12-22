// One colour per team, all light enough for dark text. Red is left for Red Cards.
const TEAM_COLOURS = ['#F472B6', '#60A5FA', '#34D399', '#FBBF24', '#C084FC', '#E2E8F0'];

export const teamColour = (id: number) => TEAM_COLOURS[id % TEAM_COLOURS.length];
