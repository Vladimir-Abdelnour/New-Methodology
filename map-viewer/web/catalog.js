/** Results-section figures in manuscript-adoption. SVG and PNG share these stems. */

export const GROUPS = [
  {
    title: "Fit and national totals",
    figures: [
      {
        id: "01_historical_parent_fit",
        title: "Historical parent fit",
        note: "S60 · 2010–2024",
        caption:
          "Observed parent EV counts against the fitted counts, and the cumulative distribution of signed percent error. Parents are those that reported registrations.",
      },
      {
        id: "02_national_trajectories",
        title: "National trajectories",
        note: "S20–S100 · 2025–2050",
        caption:
          "National EV stock and annual net additions. Additions start in 2026. 2025 is the stock-path splice and is left blank on the additions panel.",
      },
    ],
  },
  {
    title: "Tract penetration",
    figures: [
      {
        id: "03_penetration_maps_all_scenarios",
        title: "All scenarios",
        note: "2030, 2040, 2050",
        caption:
          "Tract penetration for every scenario. Rows are scenarios and columns are years. One shared 0–100 percent scale. The Map tab is the same quantity, tract by tract.",
      },
      ...["s20", "s40", "s60", "s80", "s100"].map((slug, index) => ({
        id: `03_penetration_maps_${slug}`,
        title: `S${(index + 1) * 20} maps`,
        note: "2030, 2040, 2050",
        caption: `Tract penetration for S${(index + 1) * 20} in 2030, 2040, and 2050. Shared 0–100 percent scale.`,
      })),
    ],
  },
  {
    title: "Tract EV counts",
    figures: [
      {
        id: "04_ev_count_maps_all_scenarios",
        title: "All scenarios",
        note: "2030, 2040, 2050",
        caption:
          "Tract EV counts for every scenario. One color scale is shared across scenarios and years.",
      },
      ...["s20", "s40", "s60", "s80", "s100"].map((slug, index) => ({
        id: `04_ev_count_maps_${slug}`,
        title: `S${(index + 1) * 20} maps`,
        note: "2030, 2040, 2050",
        caption: `Tract EV counts for S${(index + 1) * 20} in 2030, 2040, and 2050. Same shared count scale as the other count maps.`,
      })),
    ],
  },
  {
    title: "Where the fleet concentrates",
    figures: [
      {
        id: "05_concentration_top_decile",
        title: "Top decile of tracts",
        note: "S20–S100 · 2025–2050",
        caption:
          "Share of national EVs, and share of vehicle stock, held by the top 10 percent of tracts ranked by penetration each year. S60 is the heavier line.",
      },
    ],
  },
  {
    title: "States in 2050",
    figures: ["s20", "s40", "s60", "s80", "s100"].flatMap((slug, index) => {
      const label = `S${(index + 1) * 20}`;
      return [
        {
          id: `06_state_penetration_and_counts_${slug}`,
          title: `${label} · all states`,
          note: "2050",
          caption: `Penetration and EV counts for every state and DC in 2050 under ${label}. Each panel is sorted by its own metric. Puerto Rico is omitted.`,
        },
        {
          id: `06_state_penetration_and_counts_${slug}_top10`,
          title: `${label} · top 10`,
          note: "2050",
          caption: `The ten highest states on penetration and, separately, on EV count in 2050 under ${label}.`,
        },
      ];
    }),
  },
  {
    title: "Milestones and distributions",
    figures: [
      {
        id: "07_milestone_year_map_s60",
        title: "Year a tract reaches 25%",
        note: "S60",
        caption:
          "Calendar year each tract reaches 25 percent penetration under S60. Tracts that never reach 25 percent by 2050 are a separate class.",
      },
      {
        id: "08_milestone_shares",
        title: "Tracts past 10, 25, and 50%",
        note: "S20–S100",
        caption:
          "Percent of tracts that have reached 10, 25, and 50 percent penetration by each reported year, and the percent that have not reached each threshold by 2050.",
      },
      {
        id: "09_eap_quintile_timing_and_level",
        title: "Adoption-index quintiles",
        note: "S60",
        caption:
          "Fitted midpoint year and 2050 penetration by quintile of the tract adoption index. This is the fitted surface, not a causal income effect.",
      },
      {
        id: "10_cdf_tract_penetration",
        title: "Penetration distribution",
        note: "2030 and 2050",
        caption: "Continuous empirical distribution of tract penetration in 2030 and 2050, for all five scenarios.",
      },
      {
        id: "11_cdf_tract_ev_counts",
        title: "EV-count distribution",
        note: "2030 and 2050",
        caption: "Continuous empirical distribution of tract EV counts in 2030 and 2050. The count axis is logarithmic.",
      },
      {
        id: "12_violin_tract_penetration",
        title: "Penetration by scenario",
        note: "2030, 2040, 2050",
        caption:
          "Distribution of tract penetration. One panel per year and one violin per scenario. The bar is the interquartile range and the point is the median.",
      },
      {
        id: "13_violin_midpoint_year",
        title: "Midpoint year",
        note: "All scenarios",
        caption:
          "Distribution of the fitted midpoint year. The adoption rate is held at the estimated rate, so the midpoint is the parameter that moves.",
      },
    ],
  },
];
