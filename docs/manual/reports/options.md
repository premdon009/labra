---
title: Report options
features: [M20, M20.1]
---

# Report options

## What it's for

The same choices apply to the preview a signatory opens before releasing, and to every copy
of a released report: the paper size, whether the reference interval column is shown, whether
page 1 starts with a box of the abnormal results, and which tests are on the copy.

## Where to find it

- Before release: **Preview** on a visit's release screen (see [Releasing
  reports](releasing.md)).
- After release: **Download or print** on the report's own screen (see [Print or
  send](print-vs-digital.md)).

## Steps

1. **Paper**: A4 or A5.
2. **Reference interval column**: **Show** or **Hide**.
3. **Abnormal results box on page 1**: **Show** or **Hide**. The box lists every result
   with a flag (L, H, LL, HH or A) before the full results, so a busy doctor sees them first.
4. **Tests**: tick the ones you want on this copy. None ticked, or all of them, means the
   whole report.
5. Press **Open the preview**, **PDF to print** or **PDF to send**.

## Screenshot

![Report options with the demo data](../img/reports-options.png)

## Good to know

- The choices start from how the stored copy was made: A4, and the reference column as
  **Reference interval column on reports** in [Settings](../admin/settings.md) said at the
  time of release.
- The abnormal results box starts as **Abnormal results box at the top of reports** in
  [Settings](../admin/settings.md) says; the lab's start value leaves it out. It lists only
  the tests on this copy. When none of them has a flagged result there is no box at all,
  because a result written in words, with no flag, can't be called normal by Labra.
- A copy of only some tests says "Selected tests only: 1 of 3 on this report" on its first
  page, so nobody takes it for the whole report. It keeps the report's number and version.
- A5 always uses the plain header with the lab name and address, inside smaller margins.
- The method printed for each test is the one chosen on the result grid in the lab (see
  [Entering results](../lab/entering-results.md)); it can't be changed on a copy.
- The barcode in the report's header holds the visit number. Scan it into **Phone, patient
  or visit number, or name** on [Find patient](../frontdesk/find-patient.md) and Labra opens
  that visit.

## Related pages

- [Print or send](print-vs-digital.md)
- [Releasing reports](releasing.md)
- [Settings](../admin/settings.md)
- [Find or register a patient](../frontdesk/find-patient.md)
