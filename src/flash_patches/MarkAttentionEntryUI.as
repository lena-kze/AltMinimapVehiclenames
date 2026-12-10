package
{
   import flash.filters.ColorMatrixFilter;
   import net.wg.gui.battle.views.minimap.components.entries.personal.PingFlashMinimapEntry;
   
   public dynamic class MarkAttentionEntryUI extends PingFlashMinimapEntry
   {
      
      public function MarkAttentionEntryUI()
      {
         super();
      }
      
      public function setPingColorMatrix(param1:Array) : void
      {
         if(param1 != null && param1.length == 20)
         {
            this.filters = [new ColorMatrixFilter(param1)];
         }
         else
         {
            this.filters = [];
         }
      }
   }
}
