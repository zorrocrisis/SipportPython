# Session notes: C02 / s2

*Write right after the session.*

- **Save name:** C02_S2_BEGIN / END
- **In-game span:** From 6h to 21h (around 10 minutes)
- **Log folder copied from:** SaveData/SipportLogs/2026-11-28_14-34-45

## What actually happened

- More hauling, building, and so on...
- Built graves for the raiders. Two of them were buried.

## Planned vs actual

- Nothing to add.

## Surprises / problems

- LabelNoCount on Corpse while Bugged.
UnityEngine.StackTraceUtility:ExtractStackTrace ()
Verse.Log:Error (string)
Verse.Corpse:get_LabelNoCount ()
Verse.Thing:get_LabelShort ()
Verse.AI.JobUtility:<GetResolvedJobReport>g__GetText|4_0 (Verse.LocalTargetInfo,string&,object&)
Verse.AI.JobUtility:GetResolvedJobReport (string,Verse.LocalTargetInfo,Verse.LocalTargetInfo,Verse.LocalTargetInfo)
Verse.AI.JobDriver:ReportStringProcessed (string)
RimWorld.JobDriver_PredatorHunt:GetReport ()
Verse.AI.Job:GetReport (Verse.Pawn)
StoryRecognition.Patches.Pawn_JobTracker_Post_EndCurrentJob_Patch:Prefix (Verse.AI.Pawn_JobTracker)
(wrapper dynamic-method) MonoMod.Utils.DynamicMethodDefinition:Verse.AI.Pawn_JobTracker.EndCurrentJob_Patch1 (Verse.AI.Pawn_JobTracker,Verse.AI.JobCondition,bool,bool)
Verse.AI.JobDriver:EndJobWith (Verse.AI.JobCondition)
Verse.AI.JobDriver:TryActuallyStartNextToil ()
Verse.AI.JobDriver:ReadyForNextToil ()
Verse.AI.JobDriver:TryActuallyStartNextToil ()
Verse.AI.JobDriver:ReadyForNextToil ()
Verse.AI.JobDriver:TryActuallyStartNextToil ()
Verse.AI.JobDriver:ReadyForNextToil ()
Verse.AI.JobDriver:DriverTick ()
Verse.AI.Pawn_JobTracker:JobTrackerTick ()
Verse.Pawn:Tick ()
Verse.TickList:Tick ()
Verse.TickManager:DoSingleTick ()
Verse.TickManager:TickManagerUpdate ()
Verse.Game:UpdatePlay ()
Verse.Root_Play:Update ()

