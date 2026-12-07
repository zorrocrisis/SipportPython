# Session notes: C02 / S3

*Write right after the session.*

- **Save name:** C02_S3_BEGIN / END
- **In-game span:** From 6h to 21h (around 10 minutes)
- **Log folder copied from:** SaveData/SipportLogs/2026-11-28_14-51-02

## What actually happened

- Hauling, building. Built a couple bed for Lumi and Lucky.
- Along the way, one of the colonists discovered ancient danger. Mined into it because there could be loot. Found multiple enemies (centipede blaster, pikeman). After, the cryptosleep pods were opened and the enemies killed most of the people inside. Two of the colonists were actually hit.
- Visited by 2 people of other faction.

## Planned vs actual

- The ancient danger event.

## Surprises / problems

LabelNoCount on Corpse while Bugged.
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


[IGN_P] [Events] Line did not match expected LogEvent format, skipping: NV._CL_Timestamp_166763_Location_(199, 0, 78)_ID_B6_Actors__FullInfo_Battle: Free-for-all
UnityEngine.StackTraceUtility:ExtractStackTrace ()
Verse.Log:Warning (string)
StoryRecognition.ModLog:Write (string,string)
StoryRecognition.ModLog:Warn (string,string)
StoryRecognition.Events.GameInfoPreprocessingAsync:BuildEvents (System.Collections.Generic.List`1<string>)
StoryRecognition.Events.GameInfoPreprocessingAsync/<>c__DisplayClass3_0:<GetLogEventsAsync>b__1 ()
System.Threading.Tasks.Task`1<System.Collections.Generic.List`1<StoryRecognition.Events.LogEvent>>:InnerInvoke ()
System.Threading.Tasks.Task:Execute ()
System.Threading.Tasks.Task:ExecutionContextCallback (object)
System.Threading.ExecutionContext:RunInternal (System.Threading.ExecutionContext,System.Threading.ContextCallback,object,bool)
System.Threading.ExecutionContext:Run (System.Threading.ExecutionContext,System.Threading.ContextCallback,object,bool)
System.Threading.Tasks.Task:ExecuteWithThreadLocal (System.Threading.Tasks.Task&)
System.Threading.Tasks.Task:ExecuteEntry (bool)
System.Threading.Tasks.Task:System.Threading.IThreadPoolWorkItem.ExecuteWorkItem ()
System.Threading.ThreadPoolWorkQueue:Dispatch ()
System.Threading._ThreadPoolWaitCallback:PerformWaitCallback ()

