import { config } from '../config'
import { StockDetailMock } from './StockDetail'
import StockDetailLive from './StockDetailLive'

export default function StockDetailEntry() {
  return config.useMock ? <StockDetailMock /> : <StockDetailLive />
}
