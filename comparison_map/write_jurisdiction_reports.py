"""Write source-dated jurisdiction summary reports; do not claim missing data are zero."""
from pathlib import Path
import json

ROOT=Path(__file__).resolve().parent.parent
summary=json.loads((ROOT/'comparison_map/data/summary.json').read_text(encoding='utf-8'))
laws={
 'unincorporated':('5% of residential parcels per county police response neighborhood for non-owner-occupied STRs. A single numerical countywide legal maximum is not established; exemptions and per-neighborhood rounding matter. [2026 county agenda attachment](laws/2026-09-25_agenda_packet_proposed_STR_and_zoning_amendments.pdf).'),
 'city_of_savannah':('20% of residential parcels in each affected Downtown/Victorian ward for non-owner-occupied STVRs; not a citywide cap. A citywide numerical legal maximum is not established. [City regulations](https://www.savannahga.gov/1476/Short-Term-Vacation-Rentals).'),
 'pooler':('500 feet between property lines for new certificates, with provisions for existing operators. No fixed numeric or percentage cap has been established. [City ordinance](laws/Pooler_ordinance_2024-03A_2025.pdf).'),
 'tybee_island':('As of December 6, 2026, the 2027 sector caps are not yet in effect. Effective January 1, 2027: 175, 250, 220, and 180 units in four sectors of R-1, R-1-B, and R-2. Denominators by sector are unavailable, so percentages and an island-wide cap cannot be inferred. [City ordinance](https://cityoftybee.org/DocumentCenter/View/5464/Ordinance-2026-09-STR-REGULATIONS-Effective-January-1-2027).'),
 'thunderbolt':('70 registrations are allowed; owner-occupied STRs are excluded from this limit. As a context ratio, 70 / 1,389 estimated housing units (2020–24 ACS) = 5.04%; this is not the statutory formula or a total-rental cap. [Town ordinance, page 17](laws/Thunderbolt_STR_application_and_ordinance.pdf); [ACS estimate](https://seayora.com/housing/georgia/thunderbolt/housing-types).'),
 'garden_city':('No fixed numerical cap or percentage was established in the available city sources. [Source notes](laws/SOURCES.md).'),
 'port_wentworth':('Current STR cap, if any, was not established. [Source notes](laws/SOURCES.md).'),
 'bloomingdale':('Current STR cap, if any, was not established. [Source notes](laws/SOURCES.md).'),
 'vernonburg':('Current STR cap, if any, was not established. [Source notes](laws/SOURCES.md).')}
for region,s in summary.items():
    folder=ROOT/region;folder.mkdir(exist_ok=True)
    denominator=s['residential_parcels']
    n=s['mapped_residential_licensed_parcels']
    licensed=('No license list was supplied; the count and percentage are unknown.' if s['license_date']=='not supplied' else
      f"{s['license_source_rows']:,} source rows ({s['license_date']}); {s['mapped_license_rows']:,} rows matched to {s['mapped_licensed_parcels']:,} parcels; {s['unmapped_license_rows']:,} rows remain unmatched or ambiguous. {n:,} mapped residential parcels / {denominator:,} residential-classified SAGIS parcels = {100*n/denominator:.2f}%. This is a partial matched-parcel rate, not the percentage of active permits or homes.")
    if region=='thunderbolt':licensed+=' The 72-address source includes owner-occupied rentals and does not identify which count toward the 70-registration cap.'
    if region=='tybee_island':licensed+=' The supplied list does not establish each permit\'s current status.'
    if region=='city_of_savannah':
        licensed=(f"The supplied December 6 list contains {s['license_source_rows']:,} certificates: {s['nonowner_source_rows']:,} non-owner-occupied and {s['owner_source_rows']:,} owner-occupied. "
                  f"{s['mapped_nonowner_license_rows']:,} non-owner certificates matched to {s['mapped_nonowner_residential_parcels']:,} residential-class parcels. "
                  f"{s['nonowner_source_rows']:,} non-owner certificates / 70,632 estimated housing units (2022 ACS) = {100*s['nonowner_source_rows']/70632:.2f} per 100 housing units. "
                  "This mixes snapshot dates and counts certificates rather than unique homes; it is not a legal cap. The number of non-owner-occupied single-family rentals has not been established.")
    if region=='unincorporated':licensed+=' The default scenario excludes mapped homestead properties as an imperfect owner-occupancy proxy; the license list itself does not establish single-family status.'
    observed=f"{s['listing_centers']:,} distinct saved Airbnb listing centers / {denominator:,} residential-classified parcels = {100*s['listing_centers']/denominator:.2f} observations per 100 parcels. This is an incomplete historical scrape, not a current listing count or a verified share of homes. Privacy-shifted locations can be assigned to the wrong jurisdiction."
    (folder/'STVR_COMPARISON.md').write_text(f"# {s['name']} STVR comparison\n\n## Current legal limit\n\n{laws[region]}\n\n## Licensed rentals\n\n{licensed}\n\n## Airbnb observations\n\n{observed}\n\n## Method and sources\n\nOpen [the comparison map](../comparison_map/index.html). The [mapping audit](../comparison_map/data/license_mapping_audit.csv) preserves unresolved addresses. The [methods](../COMPARISON_NOTES.md) describe snapshots, parcel denominators, legal scope and simulation limitations.\n",encoding='utf-8')
print('Updated',len(summary),'jurisdiction reports')
