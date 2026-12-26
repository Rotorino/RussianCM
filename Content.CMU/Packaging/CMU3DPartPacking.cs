using System.Globalization;
using Robust.Shared.Serialization.Markdown;
using Robust.Shared.Serialization.Markdown.Mapping;
using Robust.Shared.Serialization.Markdown.Sequence;
using Robust.Shared.Serialization.Markdown.Value;

namespace Content.Packaging;

/// <summary>
/// Collapse the high-volume part lists in release YAML. Keep the normal prototype loader,
/// IDs, metadata, frame structure and all other fields intact.
/// </summary>
internal static class CMU3DPartPacking
{
    public static void Pack(DataNode node)
    {
        if (node is SequenceDataNode children)
        {
            foreach (var child in children)
                Pack(child);
        }

        if (node is not MappingDataNode map)
            return;

        for (var i = 0; i < map.Count; i++)
        {
            var (key, child) = map[i];
            if (key is "parts" or "baseParts" && child is SequenceDataNode { Count: > 0 } parts &&
                parts[0] is MappingDataNode first && first.Has("min") && first.Has("max"))
                map[key] = new ValueDataNode(Encode(parts));
            else
                Pack(child);
        }
    }

    // Counterpart to CMU3DPartReader. Unknown fields must never disappear during packaging.
    private static string Encode(SequenceDataNode parts)
    {
        using var memory = new MemoryStream();
        using var writer = new BinaryWriter(memory);
        writer.Write(checked((ushort) parts.Count));
        foreach (var node in parts)
        {
            var part = (MappingDataNode) node;
            foreach (var (key, _) in part)
            {
                if (key is not ("label" or "min" or "max" or "color" or "shape" or "yaw" or "pitch" or
                    "unshaded" or "singleSided" or "surface" or "surfaceAxis" or "surfaceFlipU" or "omitWhenConnected"))
                    throw new InvalidDataException($"Unhandled CMU3D model part property: {key}");
            }

            string Get(string name, string fallback) =>
                part.TryGet<ValueDataNode>(name, out var value) ? value.Value : fallback;

            writer.Write(Get("label", ""));
            WriteVector(writer, part.Get<ValueDataNode>("min").Value);
            WriteVector(writer, part.Get<ValueDataNode>("max").Value);
            writer.Write(Get("color", "#FFFFFF"));
            writer.Write(Get("shape", "Box"));
            writer.Write(float.Parse(Get("yaw", "0"), CultureInfo.InvariantCulture));
            writer.Write(float.Parse(Get("pitch", "0"), CultureInfo.InvariantCulture));
            writer.Write(bool.Parse(Get("unshaded", "false")));
            writer.Write(bool.Parse(Get("singleSided", "false")));
            writer.Write(Get("surface", ""));
            writer.Write(Get("surfaceAxis", "XZ"));
            writer.Write(bool.Parse(Get("surfaceFlipU", "false")));
            writer.Write(byte.Parse(Get("omitWhenConnected", "0"), CultureInfo.InvariantCulture));
        }
        return Convert.ToBase64String(memory.GetBuffer(), 0, checked((int) memory.Length));
    }

    private static void WriteVector(BinaryWriter writer, string value)
    {
        var xyz = value.Split(',');
        if (xyz.Length != 3)
            throw new InvalidDataException($"Invalid CMU3D vector: {value}");

        foreach (var component in xyz)
            writer.Write(float.Parse(component, CultureInfo.InvariantCulture));
    }
}
