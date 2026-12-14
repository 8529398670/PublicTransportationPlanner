// Saved trips: the Saved trips screen, and the save prompt the planner opens
// from its results (Plan.render calls Trips.save( ask , itinerary ) when this
// global exists).
//
// A saved trip keeps the ask that planned it and the itinerary chosen. Open
// puts both back in the planner without asking any source again; "plan it
// again for now" then asks for the same trip with the time cleared.
const Trips = {
  me: null,
  // The person's watches, by trip id (/api/watches), for the Watch column.
  watches: {},

  async init( me ) {
    this.me = me;
    Dom.show( Dom.get( "trips-panel" ) , true );
    Pager.sortable( "trips-table" , () => this.refresh() );
    Pager.search( "trips-table" , "trips-search" , () => this.refresh() );
    await this.refresh();
  },

  // --- saving ----------------------------------------------------------------

  pointName( point ) {
    return point.name || ( point.lat.toFixed( 3 ) + ", " + point.lon.toFixed( 3 ) );
  },

  // Asks for a name (and notes), then saves. Answers the saved trip, or null
  // when the prompt was cancelled.
  async save( ask , itinerary ) {
    if ( !ask || !itinerary ) return null;
    const points = ask.points;
    const suggested = I18n.get( "trips.default_name" )
      .replace( "{from}" , () => this.pointName( points[ 0 ] ) )
      .replace( "{to}" , () => this.pointName( points[ points.length - 1 ] ) )
      .slice( 0 , 120 );
    let created = null;
    const saved = await Dom.form( {
      title: I18n.get( "trips.save_title" ),
      submit: I18n.get( "trips.save_button" ),
      fields: [
        { name: "name" , label: I18n.get( "trips.name_label" ) , value: suggested , required: true , maxLength: 120 },
        { name: "notes" , label: I18n.get( "trips.notes_label" ) , value: "" , maxLength: 2000 },
      ],
      save: async ( values ) => {
        created = await Api.post( "/api/trips" , { name: values.name , notes: values.notes , ask: ask , itinerary: itinerary } );
      },
    } );
    if ( !saved || !created ) return null;
    const id = created.id;
    Undo.record( {
      label: I18n.get( "undo.saved_trip" ),
      toast: true,
      undo: async () => { await Api.post( "/api/trips/" + encodeURIComponent( id ) + "/delete" ); await this.refresh(); },
      redo: async () => { await Api.post( "/api/trips/" + encodeURIComponent( id ) + "/restore" ); await this.refresh(); },
    } );
    await this.refresh();
    return created;
  },

  // --- the list --------------------------------------------------------------

  stamp( iso ) {
    const date = new Date( iso );
    return isNaN( date.getTime() ) ? "" : date.toLocaleString( [] , { dateStyle: "medium" , timeStyle: "short" } );
  },

  renderRow( trip ) {
    const name = Dom.el( "div" , { class: "text-break fw-semibold" , text: trip.name } );
    const notes = trip.notes ? Dom.el( "div" , { class: "small text-body-secondary text-break" , text: trip.notes } ) : null;
    const cells = [
      Dom.el( "td" , { children: [ name , notes ].filter( Boolean ) } ),
      Dom.el( "td" , { class: "text-break" , text: trip.from_name + " → " + trip.to_name } ),
      Dom.el( "td" , { class: "text-nowrap" , text: this.stamp( trip.start ) } ),
      Dom.el( "td" , { class: "text-nowrap" , text: this.stamp( trip.end ) } ),
      Dom.el( "td" , { class: "text-nowrap" , text: Plan.duration( trip.seconds ) } ),
      Dom.el( "td" , { class: "text-nowrap" , text: Plan.costs( trip.costs ) } ),
      Dom.el( "td" , { class: "text-nowrap" , children: [ Dom.when( trip.created_at ) ] } ),
      Dom.el( "td" , { class: "text-nowrap" , children: [ this.watchSwitch( trip ) ] } ),
      Dom.el( "td" , { class: "text-nowrap" , children: [ Dom.rowActions( trip.name , [
        Dom.el( "button" , {
          class: "btn btn-sm btn-outline-primary",
          attrs: { type: "button" },
          text: I18n.get( "trips.open_button" ),
          on: { click: () => this.open( trip ) },
        } ),
        Dom.el( "button" , {
          class: "btn btn-sm btn-outline-secondary",
          attrs: { type: "button" },
          text: I18n.get( "trips.history_button" ),
          on: { click: () => PriceHistory.showTrip( trip , this.watches[ trip.id ] || null ) },
        } ),
        Dom.el( "button" , {
          class: "btn btn-sm btn-outline-secondary",
          attrs: { type: "button" , "data-write": "" },
          text: I18n.get( "trips.rename_button" ),
          on: { click: () => this.rename( trip ) },
        } ),
        Dom.el( "button" , {
          class: "btn btn-sm btn-outline-danger",
          attrs: { type: "button" , "data-write": "" },
          text: I18n.get( "trips.delete_button" ),
          on: { click: () => this.remove( trip ) },
        } ),
      ] ) ] } ),
    ];
    Dom.get( "trips-table" ).querySelector( "tbody" ).appendChild( Dom.el( "tr" , { children: cells } ) );
  },

  // The Watch column's switch: on while the trip is watched.
  watchSwitch( trip ) {
    const watch = this.watches[ trip.id ];
    const id = "trip-watch-" + trip.id;
    const box = Dom.el( "input" , {
      class: "form-check-input",
      attrs: { type: "checkbox" , role: "switch" , id: id , "data-write": "" , "aria-label": I18n.get( "trips.watch_label" ).replace( "{name}" , () => trip.name ) },
      on: { change: () => this.setWatch( trip , box.checked ) },
    } );
    box.checked = Boolean( watch && watch.enabled );
    const children = [ box ];
    if ( box.checked ) children.push( Dom.el( "label" , { class: "form-check-label small text-body-secondary ms-2" , attrs: { for: id } , text: I18n.get( "trips.watch_help" ).replace( "{hours}" , () => String( watch.every_hours ) ) } ) );
    return Dom.el( "div" , { class: "form-check form-switch mb-0" , children: children } );
  },

  async setWatch( trip , on ) {
    const base = "/api/trips/" + encodeURIComponent( trip.id );
    const turn = ( now ) => Api.post( base + ( now ? "/watch" : "/unwatch" ) );
    try {
      await Undo.run( {
        label: I18n.get( on ? "undo.watch_on" : "undo.watch_off" ),
        toast: true,
        do: async () => { await turn( on ); await this.refresh(); },
        undo: async () => { await turn( !on ); await this.refresh(); },
      } );
    } catch ( error ) {
      App.showError( error.message );
      await this.refresh();
    }
  },

  async loadWatches() {
    try {
      const data = await Api.request( "/api/watches" + Api.query( { limit: 1000 } ) );
      this.watches = {};
      data.watches.forEach( ( watch ) => { this.watches[ watch.trip_id ] = watch; } );
    } catch ( error ) {
      this.watches = {};
    }
  },

  async refresh() {
    await this.loadWatches();
    const params = Pager.params( "trips-table" );
    const fetchPage = ( offset ) => Api.request( "/api/trips" + Api.query( { offset: offset , ...params } ) );
    return Pager.load( "trips-table" , "trips" , fetchPage , this.renderRow.bind( this ) );
  },

  // --- row actions -----------------------------------------------------------

  async rename( trip ) {
    const before = { name: trip.name , notes: trip.notes };
    let after = null;
    const update = ( name , notes , expect ) => Api.post( "/api/trips/" + encodeURIComponent( trip.id ) + "/update" , { name: name , notes: notes , expect: expect } );
    const saved = await Dom.form( {
      title: I18n.get( "trips.rename_title" ),
      fields: [
        { name: "name" , label: I18n.get( "trips.name_label" ) , value: before.name , required: true , maxLength: 120 },
        { name: "notes" , label: I18n.get( "trips.notes_label" ) , value: before.notes , maxLength: 2000 },
      ],
      save: async ( values ) => {
        after = await update( values.name , values.notes , before.name );
      },
    } );
    if ( !saved || !after ) return;
    const changed = { name: after.name , notes: after.notes };
    Undo.record( {
      label: I18n.get( "undo.rename_trip" ),
      toast: true,
      undo: async () => { await update( before.name , before.notes , changed.name ); await this.refresh(); },
      redo: async () => { await update( changed.name , changed.notes , before.name ); await this.refresh(); },
    } );
    await this.refresh();
  },

  async remove( trip ) {
    const base = "/api/trips/" + encodeURIComponent( trip.id );
    try {
      await Undo.run( {
        label: I18n.get( "undo.deleted_trip" ),
        toast: true,
        do: async () => { await Api.post( base + "/delete" ); await this.refresh(); },
        undo: async () => { await Api.post( base + "/restore" ); await this.refresh(); },
      } );
    } catch ( error ) {
      App.showError( error.message );
    }
  },

  // --- open in the planner ---------------------------------------------------

  // Sets the planner's form to what was asked, so what is on screen is what
  // the trip was planned with.
  fillForm( ask ) {
    const set = ( id , value ) => {
      const input = Dom.get( id );
      if ( input && value !== undefined && value !== null && value !== "" ) input.value = value;
    };
    set( "plan-arrive" , ask.arrive_by ? "arrive" : "leave" );
    set( "plan-sort" , ask.sort );
    set( "plan-main" , ask.main || "" );
    set( "plan-walk" , ask.max_walk_minutes );
    set( "plan-access" , ask.max_access_minutes );
    if ( ask.when ) set( "plan-when" , Plan.localInput( new Date( ask.when ) ) );
    if ( ask.modes && ask.modes.length ) {
      Dom.all( "input[id^='plan-mode-']" , Dom.get( "plan-panel" ) ).forEach( ( box ) => { box.checked = ask.modes.includes( box.value ); } );
    }
  },

  async open( trip ) {
    let full;
    try {
      full = await Api.request( "/api/trips/" + encodeURIComponent( trip.id ) );
    } catch ( error ) {
      App.showError( error.message );
      return;
    }
    const ask = full.ask;
    const itinerary = full.itinerary;
    Plan.points = ask.points.map( ( point ) => ( { text: point.name , name: point.name , lat: point.lat , lon: point.lon } ) );
    Plan.fixed = {};
    ask.fixed.forEach( ( fixed ) => { Plan.fixed[ fixed.gap ] = Object.assign( {} , fixed ); } );
    this.fillForm( ask );
    // The planner's map is made when its screen first shows.
    Nav.show( "plan" );
    Plan.renderPoints();
    const first = itinerary.legs.length ? itinerary.legs[ 0 ].origin : ask.points[ 0 ];
    const last = itinerary.legs.length ? itinerary.legs[ itinerary.legs.length - 1 ].destination : ask.points[ ask.points.length - 1 ];
    Plan.lastAsk = ask;
    Plan.result = { gaps: [ { origin: first , destination: last , fixed: false , itineraries: [ itinerary ] } ] , trip: itinerary , problems: [] };
    Plan.chosen = [ 0 ];
    Plan.render();
    Dom.get( "plan-results" ).prepend( this.againBar( full ) );
  },

  // Above the opened trip: what it is, and a button to ask again for it now.
  againBar( trip ) {
    return Dom.el( "div" , {
      class: "d-flex flex-wrap align-items-center justify-content-between gap-2 mb-3",
      children: [
        Dom.el( "span" , { class: "small text-body-secondary text-break" , text: I18n.get( "trips.opened" ).replace( "{name}" , () => trip.name ) } ),
        Dom.el( "button" , {
          class: "btn btn-sm btn-primary",
          attrs: { type: "button" },
          children: [ Dom.el( "i" , { class: "bi bi-arrow-repeat me-1" , attrs: { "aria-hidden": "true" } } ) , Dom.el( "span" , { text: I18n.get( "trips.plan_again" ) } ) ],
          on: { click: () => this.planAgain( trip.ask ) },
        } ),
      ],
    } );
  },

  planAgain( saved ) {
    const ask = JSON.parse( JSON.stringify( saved ) );
    ask.when = "";
    ask.arrive_by = false;
    Dom.get( "plan-arrive" ).value = "leave";
    Dom.get( "plan-when" ).value = Plan.localInput( new Date() );
    return Plan.run( ask );
  },
};
