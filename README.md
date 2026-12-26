# xl-archive

tar and ZIP for [xlang](https://github.com/hasirciogluhq/xlang): readers and writers that stream, and extraction that
is safe by default. gzip and DEFLATE come from [xl-compress](https://github.com/hasirciogluhq/xl-compress).

```toml
[dependencies]
"github.com/hasirciogluhq/xl-archive" = "v0.1.0"
```

## One call

```xl
from "github.com/hasirciogluhq/xl-archive" import extractFile, extractOptions, createTarGz

local files = extractFile(&path, &dest, extractOptions())     // zip, tar or tar.gz, told apart by the content
local archive = createTarGz(&dir, 6)
```

| Function | Does |
| --- | --- |
| `extract`, `extractTar`, `extractTarGz`, `extractZip` `(archive: *String, dest: *String, options)` | extract a whole buffer; every name is checked before the first write |
| `extractFile`, `extractTarFile`, `extractZipFile` `(path: *String, dest: *String, options)` | extract a file without holding it in memory |
| `createTar(dir)`, `createTarGz(dir, level)`, `createZip(dir, level)` | archive a directory into a String |

They give a `Result` with an `ArchiveError`: `Truncated`, `Corrupt`, `Checksum`, `Unsupported`, `Limit`, `UnsafePath`,
`UnsafeLink`, `Exists` or `Io`.

## Options

| `ExtractOptions` field | Default |
| --- | --- |
| `maxBytes` | 4 GiB |
| `maxEntries` | 100000 |
| `maxRatio` | 200, checked from 64 MiB; 0 turns it off |
| `links` | `Links.Make` (only those that stay inside); `Skip`, `Refuse` |
| `overwrite` | false |
| `windowsNames` | true: names Windows cannot keep are refused |
| `keepModes`, `keepTimes` | true |

## Streams

`ByteSource` gives bytes, `ByteSink` takes them, `RandomSource` reads at any place. `FileStream` is all three,
`MemorySource` and `StringSink` work on a String, `GzipSource` and `GzipSink` compress on the way.

```xl
local file = FileStream()
file.openWrite(&out)
local gzip = GzipSink(file, 6)
local writer = TarWriter(gzip)
writer.beginFile(&name, size, 420, mtime)     // then write(piece) as often as needed
writer.endFile()
writer.finish()
gzip.finish()
```

`TarReader(source)` gives one entry at a time with `next()`, then its data with `read`, `copyTo` or `contents`.
`ZipReader(source)` needs `load(maxEntries)`; then `length()`, `get(i)`, `copyTo(i, sink)` and `contents(i, limit)`.
`ZipWriter(sink, level)` has the same methods as `TarWriter`, so `addTree(writer, dir)` fills either.

## Formats

- tar: ustar, pax (`path`, `linkpath`, `size`, `mtime`) and GNU long names. Sparse files are not supported. The end
  mark is required.
- ZIP: stored and deflate, ZIP64, data descriptors, UTF-8 and CP437 names, Unix modes and links, the extended
  timestamp. No encryption, no multi-disk archives.
- A ZIP time without an extended timestamp has no zone and is taken as UTC.

Security: [docs/security.md](docs/security.md). Tests: `test/run.sh`.
