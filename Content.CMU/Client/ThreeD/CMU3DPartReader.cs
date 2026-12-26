using System.IO;
using System.Numerics;
using Content.Shared.CMU14.ThreeD;
using Robust.Shared.Serialization;
using Robust.Shared.Serialization.Manager;
using Robust.Shared.Serialization.Manager.Attributes;
using Robust.Shared.Serialization.Markdown.Validation;
using Robust.Shared.Serialization.Markdown.Value;
using Robust.Shared.Serialization.TypeSerializers.Interfaces;

namespace Content.Client.CMU14.ThreeD;

/// <summary>Reads baked model parts. Editable YAML sequences still use the standard list reader.</summary>
[TypeSerializer]
public sealed class CMU3DPartReader : ITypeReader<List<CMU3DModelPart>, ValueDataNode>
{
    public List<CMU3DModelPart> Read(ISerializationManager serializationManager, ValueDataNode node,
        IDependencyCollection dependencies, SerializationHookContext hookCtx, ISerializationContext? context = null,
        ISerializationManager.InstantiationDelegate<List<CMU3DModelPart>>? instanceProvider = null)
    {
        using var stream = new MemoryStream(Convert.FromBase64String(node.Value));
        using var reader = new BinaryReader(stream);
        var count = reader.ReadUInt16();
        var result = instanceProvider?.Invoke() ?? new List<CMU3DModelPart>(count);
        for (var i = 0; i < count; i++)
        {
            var part = new CMU3DModelPart
            {
                Label = reader.ReadString(),
                Min = ReadVector(reader),
                Max = ReadVector(reader),
            };
            var color = reader.ReadString();
            part.Color = Color.TryFromName(color, out var named) ? named : Color.FromHex(color);
            part.Shape = Enum.Parse<CMU3DPartShape>(reader.ReadString(), true);
            part.Yaw = reader.ReadSingle();
            part.Pitch = reader.ReadSingle();
            part.Unshaded = reader.ReadBoolean();
            part.SingleSided = reader.ReadBoolean();
            var surface = reader.ReadString();
            if (surface.Length > 0)
                part.Surface = surface;
            part.SurfaceAxis = Enum.Parse<CMU3DSurfaceAxis>(reader.ReadString(), true);
            part.SurfaceFlipU = reader.ReadBoolean();
            part.OmitWhenConnected = reader.ReadByte();
            result.Add(part);
        }

        if (stream.Position != stream.Length)
            throw new InvalidDataException("Unexpected trailing CMU3D model part data.");
        return result;
    }

    public ValidationNode Validate(ISerializationManager serializationManager, ValueDataNode node,
        IDependencyCollection dependencies, ISerializationContext? context = null)
    {
        try
        {
            Read(serializationManager, node, dependencies, SerializationHookContext.DoSkipHooks, context);
            return new ValidatedValueNode(node);
        }
        // Invalid base64, enum names and truncated streams all become YAML validation errors.
        // The stock client sandbox only exposes the base exception for some decoding errors.
        catch (Exception e)
        {
            return new ErrorNode(node, e.Message);
        }
    }

    private static Vector3 ReadVector(BinaryReader reader) =>
        new(reader.ReadSingle(), reader.ReadSingle(), reader.ReadSingle());
}
