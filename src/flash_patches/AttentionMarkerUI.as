package
{
   import flash.display.DisplayObject;
   import flash.filters.ColorMatrixFilter;
   import net.wg.gui.battle.views.staticMarkers.location.LocationMarker;
   
   public dynamic class AttentionMarkerUI extends LocationMarker
   {
      
      public function AttentionMarkerUI()
      {
         super();
      }
      
      public function setPingColorMatrix(param1:Array) : void
      {
         var _loc2_:Array = [];
         if(param1 != null && param1.length == 20)
         {
            _loc2_ = [new ColorMatrixFilter(param1)];
         }
         if(this.greenPoint != null)
         {
            this.greenPoint.filters = _loc2_;
         }
         if(this.marker != null)
         {
            this.applyPingFilters(this.marker.locationTopElement,_loc2_);
            this.applyPingFilters(this.marker.locationLineElement,_loc2_);
            this.applyPingFilters(this.marker.highlightAnimation,_loc2_);
            this.applyPingFilters(this.marker.clickAnimation,_loc2_);
         }
      }
      
      private function applyPingFilters(param1:DisplayObject, param2:Array) : void
      {
         if(param1 != null)
         {
            param1.filters = param2;
         }
      }
   }
}
