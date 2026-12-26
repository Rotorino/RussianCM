namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DSceneCatalog
{
    internal CMU3DSceneMatch? FoldedUniform(CMU3DSceneMatch match, string? path)
    {
        if (!match.Exact || match.Model.ID != "CMU3DMapFoldedUniformJungle")
            return null;
        if (CMU3DSourceReference.Matches(path, match.Model.ReferenceRsi))
            return match;
        foreach (var pattern in new[] { "Desert", "Snow", "Classic", "Urban" })
        {
            if (_models.TryGetValue("CMU3DMapFoldedUniform" + pattern, out var model) &&
                CMU3DSourceReference.Matches(path, model.ReferenceRsi))
                return match with { Model = model };
        }
        return null;
    }
}
