# Check of an archived GFS forecast

One field was downloaded from the public NOAA archive on 26 December 2026 to confirm that a past forecast can be recovered as it was issued.

- Source: <https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.20240701/00/atmos/gfs.t00z.pgrb2.0p25.f025>, bytes 467977572-468785694 (808,123 bytes, HTTP 206).
- Last modified on the server: 1 July 2024 03:44:23 GMT. SHA-256 `884f1b8bf41fadfd5118df6efcd92b89f6e4052c3a29948bd39ecd69ddc8cde9`.
- Contents: downward shortwave radiation at the surface, run of 1 July 2024 00 UTC, averaged over forecast hours 24 to 25, on a 0.25 degree grid.
- Nearest cells at (lon, lat) (70.9, 26.9), (72.6, 23.0) and (77.0, 11.0): 10.18, 0.42 and 0.66 W/m2.

GFS radiation averages do not all cover one hour: the field at +24 h averages hours 18 to 24, the one at +25 h averages hours 24 to 25. Hourly means are therefore derived from the averaging period stated in each file.

To repeat the check:

```bash
curl -H 'Range: bytes=467977572-468785694' -o field.grib2 URL
gdalinfo -json field.grib2
gdallocationinfo -wgs84 -valonly field.grib2 LON LAT
```

## Size of the solar readings

A [Grid-India presentation](https://forumofregulators.gov.in/Data/Meetings/Minutes/91.pdf#page=16) (page 16) gives 42,671 MW of solar output and 250,070 MW of demand at 14:57 on 30 May 2024. The workbook has 45,161 and 248,688 MW at 14:00, and 37,888 and 245,871 MW at 15:00, so its clock and size are plausible.
