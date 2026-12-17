import { config } from '../config'
import Planner from './Planner'
import PlannerLive from './PlannerLive'

export default function PlannerEntry() {
  return config.useMock ? <Planner /> : <PlannerLive />
}
