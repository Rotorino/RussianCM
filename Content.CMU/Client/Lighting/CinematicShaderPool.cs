using Robust.Client.Graphics;
using Robust.Shared.Prototypes;

namespace Content.Client.CMU14.Lighting;

/// <summary>
/// Clyde queues primitives until the render-target callback returns. A mutable shader must not
/// be rebound with another source's uniforms while earlier primitives still reference it.
/// Slots grow on demand. A single pool can serve all pages of a viewport.
/// </summary>
internal sealed class CinematicShaderPool : IDisposable
{
    private readonly ShaderPrototype _prototype;
    private ShaderInstance?[] _instances;
    private readonly bool _initializeLightMask;

    public CinematicShaderPool(ShaderPrototype prototype, int capacity, bool initializeLightMask = false)
    {
        _prototype = prototype;
        _initializeLightMask = initializeLightMask;
        _instances = new ShaderInstance?[capacity];
    }

    public ShaderInstance Get(int slot)
    {
        if (slot >= _instances.Length)
            Array.Resize(ref _instances, Math.Max(slot + 1, _instances.Length * 2));
        if (_instances[slot] is { } cached)
            return cached;

        var shader = _prototype.InstanceUnique();
        // A contact may be the first use. Never overwrite a cached source mask
        // when this shader is reused after a resize or a change of batch order.
        if (_initializeLightMask)
            shader.SetParameter("light_mask", Texture.White);
        return _instances[slot] = shader;
    }

    public void Dispose()
    {
        for (var i = 0; i < _instances.Length; i++)
        {
            _instances[i]?.Dispose();
            _instances[i] = null;
        }
    }
}
