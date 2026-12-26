using System.Collections.Concurrent;
using System.Globalization;
using System.IO.Compression;
using System.Text;
using Robust.Packaging.AssetProcessing;
using Robust.Shared.Serialization.Markdown;
using Robust.Shared.Serialization.Markdown.Mapping;
using Robust.Shared.Serialization.Markdown.Sequence;
using Robust.Shared.Serialization.Markdown.Value;
using SixLabors.ImageSharp;
using SixLabors.ImageSharp.PixelFormats;

namespace Content.Packaging;

/// <summary>
/// Bake from the original pixels before the stock packer replaces RSI directories with RSICs.
/// Only dedicated 3D textures are consumed. The ordinary 2D art still goes through RSI packing.
/// </summary>
public sealed class CMU3DAssetPass : AssetPass
{
    private const string Art = "Textures/CMU14/ThreeD/";
    private readonly ConcurrentDictionary<string, AssetFile> _images = new(StringComparer.Ordinal);
    private readonly ConcurrentDictionary<ushort, string> _surfaces = new();

    protected override AssetFileAcceptResult AcceptFile(AssetFile file)
    {
        var path = file.Path;
        if (path.StartsWith("ThreeD/Prototypes/", StringComparison.Ordinal) && path.EndsWith(".yml", StringComparison.Ordinal))
        {
            using var input = file.Open();
            using var reader = new StreamReader(input);
            var yaml = new StringBuilder();
            foreach (var document in DataNodeParser.ParseYamlStream(reader))
            {
                if (document.Root is not SequenceDataNode entries)
                    throw new InvalidDataException($"Expected a sequence of CMU3D prototypes in {path}.");

                foreach (var entry in entries.Cast<MappingDataNode>())
                {
                    switch (entry.Get<ValueDataNode>("type").Value)
                    {
                        case "cmu3DSurface":
                            var slot = ushort.Parse(entry.Get<ValueDataNode>("atlasIndex").Value, CultureInfo.InvariantCulture);
                            var texture = entry.Get<ValueDataNode>("texture").Value.TrimStart('/');
                            if (slot == 0 || !_surfaces.TryAdd(slot, texture))
                                throw new InvalidDataException($"Invalid or duplicate 3D surface slot {slot} in {path}.");
                            break;
                        case "cmu3DModel":
                            CMU3DPartPacking.Pack(entry);
                            break;
                    }
                }

                yaml.Append("---\n").Append(entries).Append('\n');
            }
            SendFileFromMemory(path, Encoding.UTF8.GetBytes(yaml.ToString()));
            return AssetFileAcceptResult.Consumed;
        }

        if (!path.StartsWith("Textures/", StringComparison.Ordinal) || !path.EndsWith(".png", StringComparison.Ordinal))
            return AssetFileAcceptResult.Pass;

        _images[path] = file;
        return IsModelArt(path) ? AssetFileAcceptResult.Consumed : AssetFileAcceptResult.Pass;
    }

    private static bool IsModelArt(string path) =>
        path.StartsWith(Art, StringComparison.Ordinal) && !path.Contains(".rsi/", StringComparison.Ordinal);

    protected override void AcceptFinished()
    {
        // Report a broken authoring path before starting jobs on the thread pool.
        var used = new HashSet<string>(StringComparer.Ordinal);
        foreach (var (index, texture) in _surfaces)
        {
            if (!_images.ContainsKey(texture))
                throw new InvalidDataException($"Missing CMU3D surface {index}: {texture}");
            used.Add(texture);
        }
        foreach (var (path, image) in _images)
        {
            if (IsModelArt(path) && !used.Contains(path))
                SendFile(image);
        }

        // A change to one slot only invalidates its own page in the launcher's content cache.
        foreach (var page in _surfaces.OrderBy(pair => pair.Key).GroupBy(pair => pair.Key >> 8))
        {
            RunJob(() =>
            {
                using var output = new MemoryStream();
                using (var compressed = new DeflateStream(output, CompressionLevel.Optimal, leaveOpen: true))
                using (var writer = new BinaryWriter(compressed))
                {
                    foreach (var (index, texture) in page)
                    {
                        using var stream = _images[texture].Open();
                        using var image = Image.Load<Rgba32>(stream);
                        WriteImage(writer, index, image);
                    }
                }

                SendFileFromMemory($"ThreeD/Surfaces/{page.Key}.bin", output.ToArray());
            });
        }
    }

    private static void WriteImage(BinaryWriter writer, ushort index, Image<Rgba32> image)
    {
        if (image.Width > 256 || image.Height > 256)
            throw new InvalidDataException($"CMU3D surface {index} exceeds the maximum size of 256 pixels.");

        writer.Write(index);
        writer.Write((byte) (image.Width - 1));
        writer.Write((byte) (image.Height - 1));
        var bytes = new byte[image.Width * image.Height * 4];
        image.CopyPixelDataTo(bytes);
        writer.Write(bytes);
    }
}
