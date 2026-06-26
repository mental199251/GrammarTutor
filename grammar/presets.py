MINI_C_GRAMMAR = r"""
%start Program
%nonterm Program StmtList Stmt Decl Assign IfStmt ElsePart WhileStmt ReturnStmt Block Expr ExprTail Term TermTail Factor RelExpr RelTail
%term int float if else while return id num = + - * / == != < > <= >= ; ( ) { }

Program -> StmtList
StmtList -> Stmt StmtList | ε
Stmt -> Decl | Assign | IfStmt | WhileStmt | ReturnStmt | Block
Decl -> int id ; | float id ;
Assign -> id = Expr ;
IfStmt -> if ( RelExpr ) Block ElsePart
ElsePart -> else Block | ε
WhileStmt -> while ( RelExpr ) Block
ReturnStmt -> return Expr ;
Block -> { StmtList }
RelExpr -> Expr RelTail
RelTail -> == Expr | != Expr | < Expr | > Expr | <= Expr | >= Expr | ε
Expr -> Term ExprTail
ExprTail -> + Term ExprTail | - Term ExprTail | ε
Term -> Factor TermTail
TermTail -> * Factor TermTail | / Factor TermTail | ε
Factor -> id | num | ( Expr )
""".strip()


FEEDBACK_GRAMMAR = r"""
%start Feedback
%nonterm Feedback Score Level LevelValue Comment Errors ErrorList ErrorItem ErrorFields LineFirst TypeFirst MsgFirst AfterLine AfterType AfterMsg LineField TypeField MsgField ErrorType
%term FEEDBACK SCORE LEVEL COMMENT TEXT SUGGESTION ERRORS ERROR line type msg easy medium hard runtime logic style syntax number string { } [ ] ( ) : ; ,

Feedback -> FEEDBACK { Score Level Comment Errors }
Score -> SCORE : number ;
Level -> LEVEL : LevelValue ;
LevelValue -> easy | medium | hard
Comment -> COMMENT { TEXT : string ; SUGGESTION : string ; }
Errors -> ERRORS [ ErrorList ]
ErrorList -> ErrorItem ErrorList | ε
ErrorItem -> ERROR ( ErrorFields ) ;
ErrorFields -> LineFirst | TypeFirst | MsgFirst
LineFirst -> LineField , AfterLine
TypeFirst -> TypeField , AfterType
MsgFirst -> MsgField , AfterMsg
AfterLine -> TypeField , MsgField | MsgField , TypeField
AfterType -> LineField , MsgField | MsgField , LineField
AfterMsg -> LineField , TypeField | TypeField , LineField
LineField -> line : number
TypeField -> type : ErrorType
MsgField -> msg : string
ErrorType -> runtime | logic | style | syntax
""".strip()


AMBIGUOUS_GRAMMAR = "Vn={E};Vt={id,+,*};P={E->E + E|E * E|id};S=E"
AMBIGUOUS_SENTENCE = "id + id * id"
