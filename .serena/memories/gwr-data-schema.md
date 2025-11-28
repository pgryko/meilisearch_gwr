# GWR SQLite Database Schema

## Download
```bash
curl -J -O "https://public.madd.bfs.admin.ch/ch.zip"
```

## Tables

### building (3,334,910 rows)
Primary building information with coordinates and attributes.

| Column | Description | Example |
|--------|-------------|---------|
| EGID | Federal building ID | `11513432` |
| GDEKT | Canton code | `ZH` |
| GGDENR | Municipality BFS number | `1` |
| GGDENAME | Municipality name | `Aeugst am Albis` |
| GKODE | East coordinate (LV95) | `2679647.268` |
| GKODN | North coordinate (LV95) | `1237500.347` |
| GSTAT | Status code | `1004` |
| GKAT | Category code | `1020` |
| GBAUJ | Construction year | `2000` |
| GAREA | Area m² | `166` |
| GASTW | Floors | `3` |
| GANZWHG | Dwelling count | `2` |
| GWAERZH1 | Heating system code | `7410` |
| GENH1 | Energy source code | `7511` |

### entrance (3,427,185 rows)
Building entrances with addresses.

| Column | Description | Example |
|--------|-------------|---------|
| EGID | Building reference | `1` |
| EDID | Entrance ID | `0` |
| DEINR | House number | `20` |
| STRNAME | Street name | `Grossholzerstrasse` |
| DPLZ4 | Postal code | `8910` |
| DPLZNAME | Locality | `Affoltern am Albis` |

### dwelling (5,287,674 rows)
Dwelling units within buildings.

| Column | Description | Example |
|--------|-------------|---------|
| EGID | Building reference | `1` |
| EWID | Dwelling ID | `1` |
| EDID | Entrance reference | `0` |
| WSTWK | Floor code | `3100` |
| WAREA | Area m² | `40` |
| WAZIM | Room count | `1` |

### codes (405 rows)
Reference table for all coded values.

| Column | Description |
|--------|-------------|
| CECODID | Code value |
| CMERKM | Code type (GSTAT, GKAT, etc.) |
| CODTXTLD | German description |
| CODTXTLF | French description |
| CODTXTLI | Italian description |

## Coordinate System
- **LV95 (EPSG:2056)**: Swiss national system
- **East range**: ~2,485,000 - 2,833,000
- **North range**: ~1,075,000 - 1,295,000
