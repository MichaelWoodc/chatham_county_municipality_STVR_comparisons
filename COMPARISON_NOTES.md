# Chatham STVR scenario comparison: sources and limits

Open `comparison_map/index.html` with internet access for Leaflet and OpenStreetMap. The map shows the unincorporated county only. Each hypothetical dot is an illustrative placement, not a real permit. The greedy spacing calculation is order dependent and is not a maximum packing solution. Point-to-point distances do not reproduce Pooler's property-line measurement. The map is a preliminary comparison, not a legal or actual maximum calculation.

## Data and comparison

The county's November 9, 2026 archived FeatureServer layer 1 supplies the mapped parcel records, neighborhood labels, property-use codes and status. The download was archived under `C:/Users/Admin/OneDrive/airbnb/Research_Results/STR_Map_and_Parcel_WFL1/2026-11-09/`; the source service is https://services5.arcgis.com/CEpuXecVrKGiDoOH/ArcGIS/rest/services/STR_Map_and_Parcel_WFL1/FeatureServer/1. Residential property-use codes beginning with R yield 35,455 parcel records including 384 flagged as licensed, not necessarily unique housing units; status and parcel counts should not be treated as current verification. The county layer's September 24 data edit predates its September 25 ordinance. Existing licensed plots are retained in all modeled scenarios.

The downloaded SAGIS annual parcel digest is in `sagis_parcels/`, with source metadata and a manifest. `Download_and_Split_SAGIS_Parcels.ipynb` captures all 127,033 IDs in six independently readable GeoJSON pieces. Parcel use codes and municipality assignments need verification before deriving housing-unit counts; a parcel can contain multiple units, and land-use class does not prove a dwelling exists.

Savannah's December 6 supplied list contains 1,683 certificates, and the city's draft solid waste plan cites 70,632 total housing units from the 2022 ACS, so 1,683 / 70,632 is 2.38%. This is a ratio of different years and certificate versus housing-unit measures, not the citywide legal cap or a validated share of unique homes. https://www.savannahga.gov/DocumentCenter/View/36943/COS-2025-2034-Solid-Waste-Management-Plan-DRAFT?bidId=

## Regulatory comparison

- Unincorporated Chatham: September 25, 2026 meeting packet describes a 5% cap for non-owner-occupied rentals within designated police-response neighborhoods. The local `unincorporated/laws` excerpt is a proposed agenda attachment; verify enacted text and later amendments. See https://newsnowgeorgia.org/2026/09/25/chatham-county-sets-rental-cap-occupancy-rules-for-unincorporated-areas/.
- Savannah: 20% of residential parcels per ward for non-owner-occupied uses in specified historic districts, not a 20% citywide cap. County-neighborhood 20% is only a counterfactual. https://ga-savannah.civicplus.com/2327/STVR-Regulations
- Pooler: 500 feet measured from property line to property line; existing operators can be exempt subject to the ordinance. Local adopted ordinance in `pooler/laws`. https://www.pooler-ga.gov/resources/short-term-rentals/
- Tybee: Ordinance 2026-09 effective January 1, 2027 sets limits of 175, 250, 220, and 180 units for four sectors in R-1, R-1-B and R-2. Sector denominators, exclusions and existing licenses are needed to calculate outcome percentages. https://cityoftybee.org/DocumentCenter/View/5464/Ordinance-2026-09-STR-REGULATIONS-Effective-January-1-2027
- Garden City and Thunderbolt: permit or registration requirements are available in `garden_city/laws` and `thunderbolt/laws`. A reliable numeric cap was not established here. Port Wentworth, Bloomingdale and Vernonburg remain unresolved, not zero.

The current map is preliminary. A full jurisdiction-by-jurisdiction outcome analysis still needs zoning and ward boundaries, Tybee sectors and dwelling-unit denominators, precise property-line spacing, verified license-to-parcel matches and owner-occupancy/exemptions. No claim is made that a 20% cap would apply countywide or that an unconstrained greedy simulation reproduces ordinances.
