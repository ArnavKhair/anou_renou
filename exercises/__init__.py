from .arm_raise import ArmRaise
from .balance import Balance
from .chair_stand import ChairStand
from .five_stand import FiveStand
from .reach import FunctionalReach
from .reps import BackStep, EasyStand, HeelRaise, SideStep
from .step_test import DualTaskMarch, ShortMarch, StepTest
from .tug import TimedUpAndGo
from .turn import TurnOnTheSpot

ALL = {cls.name: cls for cls in (ChairStand, FiveStand, TimedUpAndGo, ArmRaise, Balance, TurnOnTheSpot,
                                 FunctionalReach, StepTest, DualTaskMarch, EasyStand, HeelRaise, SideStep,
                                 BackStep, ShortMarch)}
