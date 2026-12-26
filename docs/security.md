# Security

An archive is untrusted input. Each row names a test that shows the defence. The advisories are in the CVE list; they
were found in other libraries and describe the kind of attack.

## Paths and links

| Attack | Advisories | Defence | Test |
| --- | --- | --- | --- |
| `..`, absolute path, drive letter, backslash in a name | CVE-2007-4559, CVE-2018-1002200, CVE-2018-1000544, CVE-2021-32804, CVE-2021-37713 | refused; the whole-buffer and ZIP functions write nothing | `namesThatLeaveTheDirectoryWriteNothing` |
| Reserved Windows name, trailing dot or space, `:` stream | | refused on every system unless `windowsNames` is off; always on Windows | `namesThatLeaveOrConfuseAreRefused` |
| Symbolic link out of the directory, also through other links | CVE-2025-4138, CVE-2025-4330, CVE-2025-4517, CVE-2025-45582 | the target is relative, `..` only at its start and no higher than the link lies | `linksThatLeaveTheDirectoryWriteNothing`, `linkTargetsMayClimbOnlyAsHighAsTheLinkLies` |
| A file written through a link of the archive | CVE-2021-32803, CVE-2021-37701 | links are made after every file; a name has one kind | `nothingIsWrittenThroughALinkOfTheArchive` |
| A file written through a link that was there before | | every directory on the way is checked; files are created exclusively | `linksThatWereThereAreNotFollowed` |
| Hard link to a file outside | | only to a file of the same archive, made as a copy | `hardLinksToOutsideFilesAreRefused` |
| The same name twice, or in another case (Windows, macOS) | | refused | `theSameNameTwiceIsRefused`, `namesThatDifferInCaseAreTheSameFile` |
| Overwriting a file | | refused unless `overwrite` is on | `existingFilesAreKeptUnlessAsked` |
| setuid, setgid, sticky, write for everybody | | never applied | `setuidSetgidStickyAndOthersWriteAreNotApplied` |
| Very deep or long names | CVE-2024-28863 | at most 128 segments of 255 bytes, 4096 bytes in all | `veryDeepAndVeryLongNamesAreRefused` |

## Size and parsing

| Attack | Advisories | Defence | Test |
| --- | --- | --- | --- |
| Decompression bomb | CVE-2019-9674 | limits on total size, entry count and ratio (from 64 MiB) | `bombsStopAtTheRatio`, `countAndSizeLimitsHoldBeforeAnythingIsWritten` |
| ZIP entry that expands past its declared size | | the declared size is the limit of the decoder | `wrongSizesAndChecksumsAreRefused` |
| ZIP entries that share data | CVE-2019-13232, CVE-2024-0450 | overlapping entries are refused | `entriesThatShareDataAreRefused`, `oneHeaderForTwoRecordsIsRefused` |
| False entry count | CVE-2021-33196 | the directory must hold what it declares, within the limit | `aCountOrSizeThatDoesNotFitTheDirectoryIsRefused` |
| ZIP that two readers read differently | CVE-2024-24789 | the end record must end the data, offsets count from its start, local and central names agree | `bytesAfterTheCommentAndBeforeTheArchiveAreRefused`, `aLocalHeaderThatDisagreesIsRefused` |
| Huge pax or long-name header | CVE-2022-2879 | at most 1 MiB; sparse files are not read | `sparseEntriesAndHugeExtensionHeadersAreRefused` |
| Entries hidden by a wrong size in pax | CVE-2025-62518 | the pax size decides where the next header is | `thePaxSizeDecidesWhereTheNextEntryIs` |
| Cut or damaged archive | | an error, never a crash | `everyCutBeforeTheEndMarkIsTruncated`, `everyCutArchiveIsRefused`, `damagedAndRandomInputNeverPanics` |

## What is left to the caller

- Another process that changes the destination during an extraction can get around the checks. Extract into a
  directory that only you can write.
- `extractTarFile` reads the archive once. A refused entry stops it after the entries before it have been written.
  Extract into a new directory and remove it on an error.
- `Links.Skip` makes no link at all, for archives from a source you do not trust.
- The readers (`TarReader`, `ZipReader`) give names as they are in the archive. Only the extraction checks them.
- Damaged-input tests are a smoke test, not coverage-guided fuzzing.
