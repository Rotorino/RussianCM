# CMU14
"""Use only saved rock colors with a corresponding source-verified pose."""


def saved_rock_color(instance, component, library, normalize_tint):
    model = library.get(instance.get("modelId"))
    if not model or model.get("referencePrototype") != instance["prototype"]:
        return
    color = normalize_tint(component.get("color", "#FFFFFF"))
    if color == normalize_tint(model.get("bakedSpriteTint", "#FFFFFF")):
        return
    pose = library.get(model["id"] + "Tint" + color[1:])
    if (pose and pose.get("referencePrototype") == instance["prototype"]
            and pose.get("referenceState") == model.get("referenceState")
            and pose.get("referenceRsi") == model.get("referenceRsi")
            and normalize_tint(pose.get("bakedSpriteTint", "#FFFFFF")) == color):
        instance.update(modelId=pose["id"], modelStatus=pose["status"], candidateModelIds=[pose["id"]],
                        matchKind="exact", matchedPrototype=instance["prototype"])
    else:
        instance.update(modelId=None, modelStatus=None, candidateModelIds=[], matchKind="unmapped",
                        unsupportedState="Saved rock color has no matching source pose")
