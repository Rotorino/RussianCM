using Content.Shared.Bed.Sleep;
using Content.Shared.EntityConditions;
using Content.Shared.StatusEffectNew;
using Robust.Shared.Prototypes;

namespace Content.Shared.CMU14.Threats.Mobs.Ape;

// RMC sedatives use the same Unconscious status as physical knockouts.
// Gate just the reagent effect so impacts and overdose damage still work.
public sealed partial class CMUSusceptibleToSedation : EntityConditionBase<CMUSusceptibleToSedation>
{
    public override string EntityConditionGuidebookText(IPrototypeManager prototype) => string.Empty;
}

public sealed partial class CMUApeSedationSystem : EntityConditionSystem<MetaDataComponent, CMUSusceptibleToSedation>
{
    public override void Initialize()
    {
        base.Initialize();
        SubscribeLocalEvent<ApeComponent, BeforeStatusEffectAddedEvent>(OnBeforeStatus);
    }

    protected override void Condition(Entity<MetaDataComponent> entity, ref EntityConditionEvent<CMUSusceptibleToSedation> args)
    {
        args.Result = !HasComp<ApeComponent>(entity);
    }

    private void OnBeforeStatus(Entity<ApeComponent> ent, ref BeforeStatusEffectAddedEvent args)
    {
        if (args.Effect == "StatusEffectDrowsiness" || args.Effect == SleepingSystem.StatusEffectForcedSleeping)
            args.Cancelled = true;
    }
}
