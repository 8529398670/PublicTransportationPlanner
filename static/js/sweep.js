// The best time to go: plans the trip on the Plan screen from many start
// times (POST /api/journey/sweep) and lays the ways found out on one time
// line, so the quick, cheap and simple departures stand out. "Plan this"
// puts that time into the planner and plans it in full.
//
// The chart is plain HTML: one row per way to go, a bar from when you leave
// to when you arrive, colored like the planner's legs (plan-family-*).
const Sweep = {
  MAX: 24,
  result: null,

  init() {
    const form = Dom.get( "sweep-form" );
    if ( !form ) return;
    const until = Dom.get( "sweep-until" );
    const later = new Date( Date.now() + 12 * 3600 * 1000 );
    until.value = Plan.localInput( later );
    Dom.onSubmit( form , ( event ) => {
      event.preventDefault();
      return this.run();
    } );
    const recount = () => this.showCount();
    [ "sweep-until" , "sweep-every" , "plan-when" ].forEach( ( id ) => Dom.get( id ).addEventListener( "change" , recount ) );
    Dom.get( "sweep-kind" ).addEventListener( "change" , () => this.render() );
    this.showCount();
  },

  // How many times the chosen span and step mean, or null when it makes no sense.
  times() {
    const startText = Dom.get( "plan-when" ).value;
    const start = startText ? new Date( startText ) : new Date();
    const untilText = Dom.get( "sweep-until" ).value;
    if ( !untilText ) return null;
    const until = new Date( untilText );
    const every = Number( Dom.get( "sweep-every" ).value ) * 60 * 1000;
    if ( !( until > start ) ) return null;
    return { start: start , until: until , every: every , count: Math.floor( ( until - start ) / every ) + 1 };
  },

  showCount() {
    const span = this.times();
    const holder = Dom.get( "sweep-count" );
    if ( !span ) {
      Dom.text( holder , I18n.get( "sweep.need_until" ) );
      return;
    }
    const key = span.count > this.MAX ? "sweep.too_many" : "sweep.count";
    Dom.text( holder , I18n.get( key ).replace( "{count}" , String( span.count ) ).replace( "{max}" , String( this.MAX ) ) );
  },

  async run() {
    let body;
    try {
      body = Plan.ask();
    } catch ( error ) {
      Dom.toast( error.message , "warning" );
      return;
    }
    if ( !body.modes.length ) {
      Dom.toast( I18n.get( "plan.need_modes" ) , "warning" );
      return;
    }
    const span = this.times();
    if ( !span ) {
      Dom.toast( I18n.get( "sweep.need_until" ) , "warning" );
      return;
    }
    if ( span.count > this.MAX ) {
      Dom.toast( I18n.get( "sweep.too_many" ).replace( "{count}" , String( span.count ) ).replace( "{max}" , String( this.MAX ) ) , "warning" );
      return;
    }
    body.when = span.start.toISOString();
    body.until = span.until.toISOString();
    body.every_minutes = Number( Dom.get( "sweep-every" ).value );
    body.count = 6;
    this.ask = body;
    const card = Dom.get( "sweep-results-card" );
    Dom.show( card , true );
    const status = Dom.get( "sweep-status" );
    Dom.text( status , I18n.get( "sweep.working" ).replace( "{count}" , String( span.count ) ) );
    Dom.show( status , true );
    const button = Dom.get( "sweep-go" );
    button.disabled = true;
    try {
      this.result = await Api.post( "/api/journey/sweep" , body );
      this.render();
      Dom.reveal( card );
    } catch ( error ) {
      Dom.toast( error.message , "danger" );
    } finally {
      Dom.show( status , false );
      button.disabled = false;
    }
  },

  // The ways to go for the kind picked, each once: the same departure found
  // from two asked times shows one row.
  options() {
    const kind = Dom.get( "sweep-kind" ).value;
    const seen = new Set();
    const out = [];
    this.result.samples.forEach( ( sample ) => {
      const picked = kind === "best" ? ( sample.best ? [ sample.best ] : [] ) : sample.kinds.filter( ( option ) => option.kind === kind );
      picked.forEach( ( option ) => {
        const key = option.kind + "|" + option.start + "|" + option.end + "|" + option.lines.join( "," );
        if ( seen.has( key ) ) return;
        seen.add( key );
        out.push( option );
      } );
    } );
    return out.sort( ( a , b ) => new Date( a.start ) - new Date( b.start ) );
  },

  render() {
    if ( !this.result ) return;
    const problems = Dom.get( "sweep-problems" );
    if ( this.result.problems.length ) {
      Dom.swap( problems , Dom.el( "ul" , { class: "mb-0" , children: this.result.problems.map( ( p ) => Dom.el( "li" , { text: p.source + ": " + p.message } ) ) } ) );
    }
    Dom.show( problems , this.result.problems.length > 0 );
    const kind = Dom.get( "sweep-kind" );
    if ( kind.value === "transit" && !this.result.samples.some( ( s ) => s.kinds.some( ( o ) => o.kind === "transit" ) ) ) kind.value = "best";
    const options = this.options();
    if ( !options.length ) {
      Dom.swap( Dom.get( "sweep-chart" ) , Dom.el( "p" , { class: "text-body-secondary mb-0" , text: I18n.get( "sweep.nothing" ) } ) );
      Dom.swap( Dom.get( "sweep-list" ) );
      return;
    }
    const marks = this.marks( options );
    Dom.swap( Dom.get( "sweep-chart" ) , this.chart( options , marks ) );
    Dom.swap( Dom.get( "sweep-list" ) , ...options.map( ( option ) => this.row( option , marks ) ) );
  },

  // Which option is quickest, cheapest (with a known fare) and simplest.
  marks( options ) {
    const by = ( key , filter ) => {
      const pool = options.filter( filter || ( () => true ) );
      return pool.length ? pool.reduce( ( a , b ) => ( key( b ) < key( a ) ? b : a ) ) : null;
    };
    return {
      fastest: by( ( o ) => o.seconds ),
      cheapest: by( ( o ) => o.cost_usd , ( o ) => Object.keys( o.costs ).length > 0 ),
      simplest: by( ( o ) => o.transfers * 1e7 + o.seconds ),
    };
  },

  family( option ) {
    return option.kind === "flight" ? "flight" : option.kind === "road" ? "hail" : "transit";
  },

  chart( options , marks ) {
    const starts = options.map( ( o ) => new Date( o.start ).getTime() );
    const ends = options.map( ( o ) => new Date( o.end ).getTime() );
    const low = Math.min( ...starts );
    const high = Math.max( ...ends );
    const span = Math.max( high - low , 1 );
    const rows = options.map( ( option ) => {
      const left = ( new Date( option.start ).getTime() - low ) / span * 100;
      const width = Math.max( ( new Date( option.end ).getTime() - new Date( option.start ).getTime() ) / span * 100 , 0.8 );
      const best = option === marks.fastest;
      // Placed through the DOM: the CSP refuses style="..." attributes.
      const bar = Dom.el( "span" , {
        class: "sweep-bar plan-family-" + this.family( option ) + ( best ? " sweep-bar-best" : "" ),
        attrs: { title: Plan.headline( option ) },
      } );
      bar.style.left = left.toFixed( 2 ) + "%";
      bar.style.width = width.toFixed( 2 ) + "%";
      return Dom.el( "div" , { class: "sweep-row" , children: [
        Dom.el( "span" , { class: "sweep-when small text-body-secondary" , text: this.short( option.start ) } ),
        Dom.el( "span" , { class: "sweep-track" , children: [ bar ] } ),
        Dom.el( "span" , { class: "sweep-length small" , text: Plan.duration( option.seconds ) } ),
      ] } );
    } );
    return Dom.el( "div" , { attrs: { role: "img" , "aria-label": I18n.get( "sweep.chart_label" ) } , children: rows } );
  },

  // "Wed 09:38": short enough for the chart's first column.
  short( iso ) {
    const date = new Date( iso );
    return date.toLocaleDateString( [] , { weekday: "short" } ) + " " + date.toLocaleTimeString( [] , { hour: "2-digit" , minute: "2-digit" } );
  },

  row( option , marks ) {
    const badges = [];
    if ( option === marks.fastest ) badges.push( Dom.badge( I18n.get( "sweep.fastest" ) , "success" ) );
    if ( option === marks.cheapest ) badges.push( Dom.badge( I18n.get( "sweep.cheapest" ) , "info" ) );
    if ( option === marks.simplest ) badges.push( Dom.badge( I18n.get( "sweep.simplest" ) , "secondary" ) );
    const rides = option.modes.map( ( mode ) => I18n.get( "modes." + mode ) ).filter( ( text , i , all ) => all.indexOf( text ) === i );
    return Dom.el( "li" , { class: "list-group-item px-0 d-flex flex-wrap align-items-center gap-2" , children: [
      Dom.el( "div" , { class: "me-auto" , children: [
        Dom.el( "div" , { class: "d-flex flex-wrap align-items-center gap-1" , children: [ Dom.el( "span" , { class: "fw-semibold" , text: Plan.headline( option ) } ) , ...badges ] } ),
        Dom.el( "div" , { class: "small text-body-secondary" , text: rides.join( ", " ) + ( option.lines.length ? " · " + option.lines.join( ", " ) : "" ) } ),
      ] } ),
      Dom.el( "button" , {
        class: "btn btn-sm btn-outline-primary",
        attrs: { type: "button" },
        children: [ Dom.el( "i" , { class: "bi bi-signpost-split me-1" , attrs: { "aria-hidden": "true" } } ) , Dom.el( "span" , { text: I18n.get( "sweep.plan_this" ) } ) ],
        on: { click: () => this.planThis( option ) },
      } ),
    ] } );
  },

  // Plans that departure in full: leave at its start, with the same choices.
  planThis( option ) {
    const when = Dom.get( "plan-when" );
    const arrive = Dom.get( "plan-arrive" );
    const before = { when: when.value , arrive: arrive.value };
    const after = { when: Plan.localInput( new Date( option.start ) ) , arrive: "leave" };
    Undo.run( {
      label: I18n.get( "sweep.plan_this" ),
      do: () => {
        when.value = after.when;
        arrive.value = after.arrive;
        Plan.run();
      },
      undo: () => {
        when.value = before.when;
        arrive.value = before.arrive;
      },
    } );
    Dom.reveal( Dom.get( "plan-results" ) );
  },
};


